"""Read the USDC payments an account received from Horizon's full history, and classify each one.

An x402 or MPP payment on Stellar is a Soroban call to the USDC Stellar Asset Contract's `transfer`.
A classic `payment` or path payment to the same address is an ordinary wallet transfer and is kept apart.
"""
import base64
from . import USDC_ISSUER, USDC_SAC
from .http import get_json

HORIZON = "https://horizon.stellar.org"


def strkey_payload(addr):
    """32-byte payload of a G... or C... strkey."""
    return base64.b32decode(addr)[1:33]


_USDC_SCVAL = b"\x00\x00\x00\x12\x00\x00\x00\x01" + strkey_payload(USDC_SAC)  # SCV_ADDRESS, SC_ADDRESS_TYPE_CONTRACT
_TRANSFER_SCVAL = b"\x00\x00\x00\x0f\x00\x00\x00\x08transfer"                   # SCV_SYMBOL "transfer"


def _is_usdc_transfer_call(rec):
    p = rec.get("parameters") or []
    if len(p) < 2:
        return False
    try:
        return base64.b64decode(p[0]["value"]) == _USDC_SCVAL and base64.b64decode(p[1]["value"]) == _TRANSFER_SCVAL
    except Exception:
        return False


def usdc_receipts(account, max_pages=60):
    """Every USDC amount `account` received (newest first), each tagged `kind`:
    'contract_transfer' (USDC SAC transfer call: the x402/MPP shape) or 'classic' (payment op)."""
    url = f"{HORIZON}/accounts/{account}/payments?order=desc&limit=200&join=transactions"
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
            base = {"at": r["created_at"], "tx": r["transaction_hash"], "source": r.get("source_account")}
            if r["type"] == "invoke_host_function":
                if not _is_usdc_transfer_call(r):
                    continue
                for ch in r.get("asset_balance_changes") or []:
                    if ch.get("to") == account and ch.get("asset_code") == "USDC" and ch.get("asset_issuer") == USDC_ISSUER:
                        out.append({**base, "kind": "contract_transfer", "payer": ch.get("from"),
                                    "amount": float(ch["amount"]), "relayed": ch.get("from") != r.get("source_account")})
            elif r["type"] in ("payment", "path_payment_strict_send", "path_payment_strict_receive"):
                if r.get("to") == account and r.get("asset_code") == "USDC" and r.get("asset_issuer") == USDC_ISSUER:
                    out.append({**base, "kind": "classic", "payer": r.get("from"), "amount": float(r["amount"]), "relayed": False})
        url = d["_links"]["next"]["href"]
    return out
