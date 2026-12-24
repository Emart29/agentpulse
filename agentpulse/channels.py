"""Count MPP sessions: payment channels opened on Stellar mainnet, and what sellers were paid out of them.

In an MPP session an agent locks a deposit in a one-way channel contract, pays per call with signed vouchers off-chain,
and the seller collects the total with `settle` or `close`. Only the deposit, the payout and the refund reach the chain:
the number of calls inside a session does not, so sessions are counted apart from per-call payments.

Discovery: every contract known to run one of the published channel builds. State: the contract's own storage, over RPC.
Dates and transactions: Horizon's history of the accounts named in that storage, which must add up to the same payout.
"""
import base64, struct
from . import USDC_DECIMALS, USDC_SAC
from .horizon import HORIZON
from .http import get_json, post_json

RPC = "https://mainnet.sorobanrpc.com"
CATALOGUE = "https://raw.githubusercontent.com/stellar-experimental/contract-wasms/main/instances"
SOURCE = "https://github.com/stellar-experimental/one-way-channel"
# Builds of the one-way-channel contract seen on mainnet, by the SHA-256 of their code. All expose the same interface.
CHANNEL_BUILDS = (
    "3fa539813cd0aa12bf73b3fbb2013ab9e7249a0a7b82825fe7f3531350947b62",
    "ab3bb0da02d07610872b4a2f5dbbe9cf0a40e0544f63981097604f9d08d2a164",
    "d6717aa80e0a1e6f5e6e6b5a8a4c00219ecbd1d3c5be61a44134324dd56e7df2",
)
XLM_SAC = "CAS3J7GYLGXMF6TDJBBYYSE3HQ6BBSMLNUQ34T6TZMYMW2EVH34XOWMA"
TOKENS = {USDC_SAC: "USDC", XLM_SAC: "XLM"}
_ACCOUNT, _CONTRACT = 6 << 3, 2 << 3  # strkey version bytes for G... and C...


def strkey(payload, version):
    data, crc = bytes([version]) + payload, 0
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021 if crc & 0x8000 else crc << 1) & 0xFFFF
    return base64.b32encode(data + struct.pack("<H", crc)).decode()


class _Reader:
    """Reads the few XDR types a channel's storage uses."""

    def __init__(self, raw):
        self.raw, self.at = raw, 0

    def take(self, n):
        if self.at + n > len(self.raw):
            raise ValueError("XDR ended early")
        self.at += n
        return self.raw[self.at - n:self.at]

    def u32(self):
        return int.from_bytes(self.take(4), "big")

    def opaque(self):
        n = self.u32()
        data = self.take(n)
        self.take(-n % 4)
        return data

    def address(self):
        kind = self.u32()
        if kind == 0:
            self.u32()  # public key type
            return strkey(self.take(32), _ACCOUNT)
        if kind == 1:
            return strkey(self.take(32), _CONTRACT)
        raise ValueError(f"address type {kind}")

    def value(self):
        kind = self.u32()
        if kind == 0:
            return bool(self.u32())
        if kind == 1:
            return None
        if kind in (3, 4):
            return int.from_bytes(self.take(4), "big", signed=kind == 4)
        if kind in (5, 6):
            return int.from_bytes(self.take(8), "big", signed=kind == 6)
        if kind in (9, 10):
            return int.from_bytes(self.take(16), "big", signed=kind == 10)
        if kind == 13:
            return self.opaque().hex()
        if kind in (14, 15):
            return self.opaque().decode()
        if kind == 16:
            return [self.value() for _ in range(self.u32())] if self.u32() else []
        if kind == 17:
            return self.pairs()
        if kind == 18:
            return self.address()
        raise ValueError(f"value type {kind}")

    def pairs(self):
        if not self.u32():
            return {}
        out = {}
        for _ in range(self.u32()):
            key = self.value()
            out[key[0] if isinstance(key, list) else key] = self.value()
        return out


def decode_instance(xdr):
    """(contract address, code hash, storage) of a contract instance entry returned by getLedgerEntries.
    Storage is None unless the contract runs a known channel build: other contracts may store types not read here."""
    r = _Reader(base64.b64decode(xdr))
    if r.u32() != 6:
        raise ValueError("not contract data")
    r.u32()  # extension point
    contract = r.address()
    if r.u32() != 20:
        raise ValueError("not an instance key")
    r.u32()  # durability
    if r.u32() != 19:
        raise ValueError("not an instance")
    if r.u32() != 0:
        return contract, None, None  # a built-in asset contract
    build = r.take(32).hex()
    return contract, build, r.pairs() if build in CHANNEL_BUILDS else None


def _instance_key(contract):
    raw = struct.pack(">II", 6, 1) + base64.b32decode(contract)[1:33] + struct.pack(">II", 20, 1)
    return base64.b64encode(raw).decode()


def channel_states(contracts):
    """Storage of each contract that runs a known channel build."""
    out = {}
    contracts = sorted(contracts)
    for i in range(0, len(contracts), 100):
        keys = [_instance_key(c) for c in contracts[i:i + 100]]
        d = post_json(RPC, {"jsonrpc": "2.0", "id": 1, "method": "getLedgerEntries", "params": {"keys": keys}})
        if "result" not in d:
            raise RuntimeError(f"RPC refused the request: {d.get('error')}")
        for e in d["result"].get("entries") or []:
            contract, build, storage = decode_instance(e["xdr"])
            if storage is not None:
                out[contract] = {"build": build, "ledger": d["result"]["latestLedger"], **storage}
    return out


def _history(account, max_pages=60):
    url = f"{HORIZON}/accounts/{account}/payments?order=desc&limit=200"
    for _ in range(max_pages):
        try:
            d = get_json(url)
        except Exception as e:
            if "404" in str(e):
                return
            raise
        if not d["_embedded"]["records"]:
            return
        yield from (r for r in d["_embedded"]["records"] if r["type"] == "invoke_host_function")
        url = d["_links"]["next"]["href"]


def _catalogue():
    found = set()
    for build in CHANNEL_BUILDS:
        found |= set(get_json(f"{CATALOGUE}/{build}.json"))
    return found


def _movements(account):
    """Token movements between `account` and any contract, one per transfer, oldest first."""
    out = []
    for r in _history(account):
        for ch in r.get("asset_balance_changes") or []:
            a, b = ch.get("from") or "", ch.get("to") or ""
            if ch.get("type") == "transfer" and {a[:1], b[:1]} == {"C", "G"}:
                out.append({"at": r["created_at"], "tx": r["transaction_hash"], "from": a, "to": b,
                            "amount": round(float(ch["amount"]) * 10 ** USDC_DECIMALS),
                            "asset": ch.get("asset_code") or ("XLM" if ch.get("asset_type") == "native" else None)})
    return out[::-1]


def sessions(sellers=()):
    """One row per payment channel found on mainnet, newest first. `sellers` are the known seller addresses: their history
    is searched too, and a channel one of them funded is marked, since that is more likely a trial than a customer."""
    known, histories, looked = _catalogue(), {}, set()
    states = channel_states(known)
    # The catalogue can lag, so channels are also looked for in the histories of sellers and of accounts already using them.
    while True:
        accounts = {a for s in states.values() for a in (s["From"], s["To"]) if a.startswith("G")} | set(sellers)
        for a in sorted(accounts - set(histories)):
            histories[a] = _movements(a)
        seen = {x for moves in histories.values() for m in moves for x in (m["from"], m["to"]) if x.startswith("C")}
        new = seen - looked - set(states)
        looked |= new
        found = channel_states(new) if new else {}
        states.update(found)
        if not found:
            break
    by_channel = {}
    for moves in histories.values():
        for m in moves:
            for c in (m["from"], m["to"]):
                if c in states:
                    by_channel.setdefault(c, {})[(m["tx"], m["from"], m["to"], m["amount"])] = m
    rows = []
    for channel, s in states.items():
        moves = sorted(by_channel.get(channel, {}).values(), key=lambda m: m["at"])
        into = [m for m in moves if m["to"] == channel]
        paid = [m for m in moves if m["to"] == s["To"] and s["To"] != s["From"]]
        withdrawn = s.get("WithdrawnAmount", 0)
        scale = 10 ** USDC_DECIMALS
        rows.append({
            "channel": channel, "build": s["build"][:8], "funder": s["From"], "seller": s["To"], "token": s["Token"],
            "asset": TOKENS.get(s["Token"]) or next((m["asset"] for m in moves if m["asset"]), None),
            "opened": into[0]["at"] if into else None, "open_tx": into[0]["tx"] if into else None,
            "deposited": sum(m["amount"] for m in into) / scale,
            "paid": withdrawn / scale, "last_paid": paid[-1]["at"] if paid else None, "paid_txs": [m["tx"] for m in paid],
            "status": ("open" if "CloseEffectiveAtLedger" not in s else
                       "closed" if s["CloseEffectiveAtLedger"] <= s["ledger"] else "closing"),
            "funded_by_seller": s["From"] == s["To"] or s["From"] in sellers,
            "matches_horizon": sum(m["amount"] for m in paid) == withdrawn,
        })
    return sorted(rows, key=lambda r: (r["opened"] or "", r["channel"]), reverse=True)


def summarise(rows):
    """Totals for the dashboard. Amounts are per asset: USDC and XLM are never added together."""
    paid = [r for r in rows if r["paid"]]
    assets = {}
    for r in paid:
        a = assets.setdefault(r["asset"] or r["token"], {"sessions": 0, "paid": 0.0})
        a["sessions"] += 1
        a["paid"] = round(a["paid"] + r["paid"], 7)
    return {
        "opened": len(rows), "paid": len(paid), "funders": len({r["funder"] for r in rows}), "sellers": len({r["seller"] for r in rows}),
        "funded_by_seller": sum(r["funded_by_seller"] for r in rows),
        "paid_by_others": sum(not r["funded_by_seller"] for r in paid),
        "still_open": sum(r["status"] == "open" for r in rows),
        "by_asset": dict(sorted(assets.items(), key=lambda kv: -kv[1]["sessions"])),
        "first_opened": min((r["opened"] for r in rows if r["opened"]), default=None),
        "last_opened": max((r["opened"] for r in rows if r["opened"]), default=None),
        "payout_mismatches": sum(not r["matches_horizon"] for r in rows),
    }
