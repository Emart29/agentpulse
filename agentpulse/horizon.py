"""Read the USDC payments an account has received, from Horizon's full history."""
from . import USDC_ISSUER
from .http import get_json

HORIZON = "https://horizon.stellar.org"


def usdc_credits(account, max_pages=50):
    """Return every USDC credit to `account` (newest first) as dicts with time, amount and operation link."""
    url = f"{HORIZON}/accounts/{account}/effects?order=desc&limit=200"
    out = []
    for _ in range(max_pages):
        try:
            d = get_json(url)
        except Exception as e:  # unfunded accounts return 404
            if "404" in str(e):
                return out
            raise
        recs = d["_embedded"]["records"]
        if not recs:
            break
        for r in recs:
            if r["type"] == "account_credited" and r.get("asset_code") == "USDC" and r.get("asset_issuer") == USDC_ISSUER:
                out.append({"at": r["created_at"], "amount": float(r["amount"]),
                            "op": r["_links"]["operation"]["href"].rsplit("/", 1)[-1]})
        url = d["_links"]["next"]["href"]
    return out
