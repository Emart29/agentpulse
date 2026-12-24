"""Build the AgentPulse dataset: Stellar x402 sellers from the Bazaar, joined with the payments Horizon shows they received.

Run: python -m agentpulse.build   (writes data/ and the public API under docs/api/v1/)
"""
import collections, datetime, json, os
from . import USDC_DECIMALS
from . import channels
from .bazaar import stellar_resources
from .horizon import usdc_receipts

# Sellers known from public source code rather than the Bazaar; each entry cites its evidence.
EXTRA_SELLERS = {
    "GDK3AVW3YE6UL3J4WLNKBMP65KSY32YPUKIOC6PXW65XJ3LEG3YIDXXB": {
        "name": "MPP Router", "evidence": "https://github.com/mpprouter/rozo-mpprouter/blob/main/docs/spec/stellar-x402.md"},
    "GCCVHOHJ72ZG2NOXD5DUAEDL3JEITF5XLGBV5DAXC5KO34ZQO44DA24K": {
        "name": "StellarExpert API", "evidence": "payment-required header of https://api.stellar.expert/explorer/public/asset/..."},
}
# A credit counts as a likely per-call agent payment when it is at most this many USDC.
MICRO_MAX = 1.0
SESSIONS_FILE = "docs/api/v1/sessions.json"


def main(out_dir="data"):
    os.makedirs(out_dir, exist_ok=True)
    sellers = collections.defaultdict(lambda: {"resources": [], "sources": set()})
    for r in stellar_resources():
        s = sellers[r["pay_to"]]
        price = int(r["price_raw"]) / 10 ** USDC_DECIMALS if r.get("price_raw") and str(r["price_raw"]).isdigit() else None
        s["resources"].append({"url": r["resource"], "price_usdc": price, "description": r["description"]})
        s["sources"].add("x402 Bazaar")
    for addr, meta in EXTRA_SELLERS.items():
        sellers[addr]["sources"].add(meta["evidence"]); sellers[addr]["name"] = meta["name"]
    rows, all_pay, payers_all = [], [], set()
    for addr, s in sellers.items():
        rec = usdc_receipts(addr)
        pay = [r for r in rec if r["kind"] == "contract_transfer" and r["amount"] <= MICRO_MAX]
        classic = [r for r in rec if r["kind"] == "classic"]
        payers = {r["payer"] for r in pay}
        payers_all |= payers
        all_pay += [dict(r, seller=addr) for r in pay]
        rows.append({
            "pay_to": addr, "name": s.get("name"), "sources": sorted(s["sources"]),
            "resources": s["resources"], "listed_endpoints": len(s["resources"]),
            "payments": len(pay), "usdc": round(sum(r["amount"] for r in pay), 7),
            "payers": len(payers), "relayed_share": round(sum(r["relayed"] for r in pay) / len(pay), 3) if pay else None,
            "classic_transfers_excluded": len(classic),
            "first_paid": pay[-1]["at"] if pay else None, "last_paid": pay[0]["at"] if pay else None,
            "daily": dict(sorted(collections.Counter(r["at"][:10] for r in pay).items())),
            "sample_txs": [r["tx"] for r in pay[:5]],
        })
    rows.sort(key=lambda r: (-r["payments"], r["pay_to"]))
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    daily = collections.defaultdict(lambda: [0, 0.0])
    for r in all_pay:
        daily[r["at"][:10]][0] += 1; daily[r["at"][:10]][1] += r["amount"]
    summary_story = story(rows, all_pay, now)
    session_data = mpp_sessions(set(sellers), now)
    summary = {
        "generated_at": now,
        "sellers_listed": len(rows),
        "sellers_ever_paid": sum(1 for r in rows if r["payments"]),
        "endpoints_listed": sum(r["listed_endpoints"] for r in rows),
        "payments": len(all_pay),
        "usdc": round(sum(r["amount"] for r in all_pay), 4),
        "paying_accounts": len(payers_all),
        "relayed_share": round(sum(r["relayed"] for r in all_pay) / len(all_pay), 3) if all_pay else None,
        "first_payment": min((r["at"] for r in all_pay), default=None),
        "daily": [{"date": d, "payments": v[0], "usdc": round(v[1], 4)} for d, v in sorted(daily.items())],
        **summary_story,
        "mpp_sessions": {"as_of": session_data["generated_at"], **session_data["summary"]},
        "method": ("Sellers: x402 Bazaar resources whose payment option is stellar:pubnet, plus sellers cited in public source. "
                   f"Payments: Soroban calls to the USDC Stellar Asset Contract's transfer function that credited a seller address "
                   f"with at most {MICRO_MAX} USDC, from Horizon. Classic USDC payments to the same addresses are counted separately and excluded. "
                   "MPP sessions: payment channels running a published one-way-channel build, read from contract storage and checked "
                   "against Horizon; they are not added to the payment totals."),
    }
    json.dump(rows, open(f"{out_dir}/sellers.json", "w"), indent=1)
    json.dump(summary, open(f"{out_dir}/summary.json", "w"), indent=1)
    json.dump(session_data, open(SESSIONS_FILE, "w"), indent=1)
    publish(rows, summary)
    print(json.dumps(summary, indent=1))


def mpp_sessions(sellers, now, path=SESSIONS_FILE):
    """Today's payment channels. If a source is down, the last published ones are kept with their own date."""
    try:
        rows = channels.sessions(sellers)
        return {"generated_at": now, "source": channels.SOURCE, "summary": channels.summarise(rows), "sessions": rows}
    except Exception as e:
        if not os.path.exists(path):
            raise
        print(f"MPP sessions not refreshed, keeping the last ones: {e!r}")
        return json.load(open(path))


def story(rows, pay, now_iso):
    """Funnel, trend and agent-side figures for the dashboard."""
    now = datetime.datetime.fromisoformat(now_iso)
    def window(days_from, days_to):
        lo = (now - datetime.timedelta(days=days_from)).isoformat()
        hi = (now - datetime.timedelta(days=days_to)).isoformat()
        return [r for r in pay if lo <= r["at"] < hi]
    last30, prev30 = window(30, 0), window(60, 30)
    def agg(w):
        return {"payments": len(w), "usdc": round(sum(r["amount"] for r in w), 4), "payers": len({r["payer"] for r in w}),
                "sellers": len({r["seller"] for r in w})}
    paid_sellers = {r["pay_to"] for r in rows if r["payments"]}
    active30 = {r["seller"] for r in last30}
    funnel = {
        "endpoints_listed": sum(r["listed_endpoints"] for r in rows),
        "endpoints_of_paid_sellers": sum(r["listed_endpoints"] for r in rows if r["pay_to"] in paid_sellers),
        "sellers_listed": len(rows),
        "sellers_ever_paid": len(paid_sellers),
        "sellers_paid_last_30d": len(active30),
    }
    by_payer = collections.defaultdict(lambda: {"payments": 0, "sellers": set(), "usdc": 0.0})
    for r in pay:
        b = by_payer[r["payer"]]; b["payments"] += 1; b["sellers"].add(r["seller"]); b["usdc"] += r["amount"]
    counts = sorted((b["payments"] for b in by_payer.values()), reverse=True)
    total = sum(counts) or 1
    top3 = sum(counts[:3]) / total
    multi = sum(1 for b in by_payer.values() if len(b["sellers"]) > 1)
    amounts = sorted(r["amount"] for r in pay)
    monthly = collections.defaultdict(lambda: [0, 0.0, set()])
    for r in pay:
        m = monthly[r["at"][:7]]; m[0] += 1; m[1] += r["amount"]; m[2].add(r["payer"])
    return {
        "funnel": funnel,
        "last_30d": agg(last30), "previous_30d": agg(prev30),
        "agents": {
            "paying_accounts": len(by_payer),
            "median_payments_per_account": counts[len(counts) // 2] if counts else 0,
            "top3_share_of_payments": round(top3, 3),
            "accounts_paying_more_than_one_seller": multi,
        },
        "median_payment_usdc": amounts[len(amounts) // 2] if amounts else None,
        "monthly": [{"month": k, "payments": v[0], "usdc": round(v[1], 4), "payers": len(v[2])} for k, v in sorted(monthly.items())],
    }


def publish(rows, summary, api_dir="docs/api/v1"):
    """Write the public API: summary.json, sellers.json (without resource lists) and one file per seller."""
    os.makedirs(f"{api_dir}/sellers", exist_ok=True)
    json.dump(summary, open(f"{api_dir}/summary.json", "w"), indent=1)
    slim = [{k: v for k, v in r.items() if k not in ("resources", "daily")} | {"hosts": sorted({u["url"].split("/")[2] for u in r["resources"] if u.get("url")})} for r in rows]
    json.dump(slim, open(f"{api_dir}/sellers.json", "w"), indent=1)
    for r in rows:
        json.dump(r, open(f"{api_dir}/sellers/{r['pay_to']}.json", "w"), indent=1)


if __name__ == "__main__":
    main()
