"""Discover x402 resources that accept payment on Stellar mainnet from the public x402 Bazaar."""
import time
from .http import get_json

BAZAAR = "https://api.cdp.coinbase.com/platform/v2/x402/discovery/resources"
STELLAR_MAINNET = "stellar:pubnet"


def stellar_resources(page_size=1000, pause=1.0):
    """Yield one record per (resource, Stellar payment option) found in the Bazaar."""
    offset, total = 0, None
    while total is None or offset < total:
        d = get_json(f"{BAZAAR}?limit={page_size}&offset={offset}")
        total = d.get("pagination", {}).get("total", 0)
        items = d.get("items", [])
        if not items:
            break
        for item in items:
            for a in item.get("accepts", []):
                if a.get("network") != STELLAR_MAINNET:
                    continue
                yield {
                    "resource": item.get("resource"),
                    "description": (item.get("metadata") or {}).get("description") or a.get("description"),
                    "pay_to": a.get("payTo"),
                    "asset": a.get("asset"),
                    "price_raw": a.get("maxAmountRequired") or a.get("amount"),
                    "scheme": a.get("scheme"),
                    "last_updated": item.get("lastUpdated"),
                }
        offset += len(items)
        time.sleep(pause)
