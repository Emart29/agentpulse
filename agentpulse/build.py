"""Build the AgentPulse dataset: Stellar x402 sellers from the Bazaar, joined with the payments Horizon shows they received.

Run: python -m agentpulse.build   (writes data/sellers.json and data/summary.json)
"""
import collections, datetime, json, os
from . import USDC_DECIMALS
from .bazaar import stellar_resources
from .horizon import usdc_credits

# Sellers known from public source code rather than the Bazaar; each entry cites its evidence.
EXTRA_SELLERS = {
    "GDK3AVW3YE6UL3J4WLNKBMP65KSY32YPUKIOC6PXW65XJ3LEG3YIDXXB": {
        "name": "MPP Router", "evidence": "https://github.com/mpprouter/rozo-mpprouter/blob/main/docs/spec/stellar-x402.md"},
    "GCCVHOHJ72ZG2NOXD5DUAEDL3JEITF5XLGBV5DAXC5KO34ZQO44DA24K": {
        "name": "StellarExpert API", "evidence": "payment-required header of https://api.stellar.expert/explorer/public/asset/..."},
}
# A credit counts as a likely per-call agent payment when it is at most this many USDC.
MICRO_MAX = 1.0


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
    rows = []
    for addr, s in sellers.items():
        credits = usdc_credits(addr)
        micro = [c for c in credits if c["amount"] <= MICRO_MAX]
        rows.append({
            "pay_to": addr, "name": s.get("name"), "sources": sorted(s["sources"]),
            "resources": s["resources"], "listed_endpoints": len(s["resources"]),
            "payments": len(micro), "usdc": round(sum(c["amount"] for c in micro), 7),
            "payers_hint": None,
            "first_paid": micro[-1]["at"] if micro else None, "last_paid": micro[0]["at"] if micro else None,
            "daily": dict(sorted(collections.Counter(c["at"][:10] for c in micro).items())),
            "sample_ops": [c["op"] for c in micro[:5]],
        })
    rows.sort(key=lambda r: (-r["payments"], r["pay_to"]))
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    summary = {
        "generated_at": now,
        "sellers_listed": len(rows),
        "sellers_ever_paid": sum(1 for r in rows if r["payments"]),
        "endpoints_listed": sum(r["listed_endpoints"] for r in rows),
        "payments": sum(r["payments"] for r in rows),
        "usdc": round(sum(r["usdc"] for r in rows), 4),
        "method": f"Sellers: x402 Bazaar resources with network stellar:pubnet, plus sellers cited in public source. "
                  f"Payments: USDC credits of at most {MICRO_MAX} USDC to each seller address, from Horizon account effects.",
    }
    json.dump(rows, open(f"{out_dir}/sellers.json", "w"), indent=1)
    json.dump(summary, open(f"{out_dir}/summary.json", "w"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
