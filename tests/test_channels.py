"""Offline tests for the MPP session counter: python -m unittest discover tests"""
import base64, struct, unittest
from unittest import mock
from agentpulse import channels, USDC_SAC

FUNDER = channels.strkey(b"\x01" * 32, channels._ACCOUNT)
SELLER = channels.strkey(b"\x02" * 32, channels._ACCOUNT)
CHANNEL = channels.strkey(b"\x03" * 32, channels._CONTRACT)
OTHER = channels.strkey(b"\x04" * 32, channels._CONTRACT)
BUILD = channels.CHANNEL_BUILDS[0]
u32 = lambda n: struct.pack(">I", n)


def symbol(s):
    return u32(15) + u32(len(s)) + s.encode() + b"\0" * (-len(s) % 4)


def address(a):
    raw = base64.b32decode(a)[1:33]
    return u32(18) + (u32(0) + u32(0) if a[0] == "G" else u32(1)) + raw


def entry(contract, build, storage):
    head = u32(6) + u32(0) + address(contract)[4:] + u32(20) + u32(1) + u32(19) + u32(0) + bytes.fromhex(build)
    items = b"".join(u32(16) + u32(1) + u32(1) + symbol(k) + v for k, v in storage.items())
    return base64.b64encode(head + u32(1) + u32(len(storage)) + items).decode()


def storage(paid=0, close_at=None):
    out = {"From": address(FUNDER), "To": address(SELLER), "Token": address(USDC_SAC)}
    if paid:
        out["WithdrawnAmount"] = u32(10) + paid.to_bytes(16, "big")
    if close_at:
        out["CloseEffectiveAtLedger"] = u32(3) + u32(close_at)
    return out


def move(at, a, b, amount):
    return {"created_at": at, "transaction_hash": at, "type": "invoke_host_function",
            "asset_balance_changes": [{"type": "transfer", "from": a, "to": b, "amount": amount, "asset_code": "USDC"}]}


class Channels(unittest.TestCase):
    def run_sessions(self, entries, history, catalogue=(CHANNEL,), sellers=()):
        def rpc(url, body):
            keys = {channels._instance_key(c): x for c, x in entries.items()}
            return {"result": {"latestLedger": 100, "entries": [{"xdr": keys[k]} for k in body["params"]["keys"] if k in keys]}}
        with mock.patch.object(channels, "post_json", rpc), mock.patch.object(channels, "_catalogue", lambda: set(catalogue)), \
                mock.patch.object(channels, "_history", lambda a: iter(history)):
            return channels.sessions(sellers)

    def test_address_round_trip(self):
        self.assertEqual(channels.strkey(base64.b32decode(USDC_SAC)[1:33], channels._CONTRACT), USDC_SAC)

    def test_paid_session(self):
        history = [move("2026-01-02", CHANNEL, SELLER, "0.2000000"), move("2026-01-02", CHANNEL, FUNDER, "0.3000000"),
                   move("2026-01-01", FUNDER, CHANNEL, "0.5000000")]
        row, = self.run_sessions({CHANNEL: entry(CHANNEL, BUILD, storage(2000000, close_at=90))}, history)
        self.assertEqual((row["deposited"], row["paid"], row["status"], row["opened"]), (0.5, 0.2, "closed", "2026-01-01"))
        self.assertTrue(row["matches_horizon"])
        self.assertFalse(row["funded_by_seller"])

    def test_refund_is_not_a_payment(self):
        history = [move("2026-01-02", CHANNEL, FUNDER, "0.5000000"), move("2026-01-01", FUNDER, CHANNEL, "0.5000000")]
        rows = self.run_sessions({CHANNEL: entry(CHANNEL, BUILD, storage(close_at=200))}, history, sellers={FUNDER})
        self.assertEqual((rows[0]["paid"], rows[0]["status"], rows[0]["funded_by_seller"]), (0, "closing", True))
        self.assertEqual(channels.summarise(rows)["paid"], 0)

    def test_payout_missing_from_horizon_is_flagged(self):
        rows = self.run_sessions({CHANNEL: entry(CHANNEL, BUILD, storage(2000000))}, [])
        self.assertEqual(channels.summarise(rows)["payout_mismatches"], 1)

    def test_channel_missing_from_catalogue_is_found_and_other_contracts_ignored(self):
        history = [move("2026-01-01", FUNDER, CHANNEL, "0.5000000"), move("2026-01-01", FUNDER, OTHER, "9.0000000")]
        entries = {CHANNEL: entry(CHANNEL, BUILD, storage()), OTHER: entry(OTHER, "ab" * 32, {})}
        rows = self.run_sessions(entries, history, catalogue=(), sellers={FUNDER})
        self.assertEqual([r["channel"] for r in rows], [CHANNEL])


if __name__ == "__main__":
    unittest.main()
