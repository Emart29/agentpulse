"""Record today's snapshot on Stellar, and verify a published snapshot against the chain.

Publish (needs the Stellar CLI and the publisher key):
    python -m agentpulse.attest publish
Verify (needs only the Stellar CLI; anyone can run it):
    python -m agentpulse.attest verify [YYYYMMDD]
"""
import datetime, hashlib, json, re, subprocess, sys

NETWORK = "testnet"
CONTRACT = "CAYYVHBRSOMMJHEQQYY5GTSIJANHTJVSLWIYJZ2BEGUEAAXSGX2YGS7Q"
SOURCE = "agentpulse-publisher"
API = "docs/api/v1"


def digest(path=f"{API}/sellers.json"):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def invoke(args, send=True):
    cmd = ["stellar", "contract", "invoke", "--id", CONTRACT, "--network", NETWORK, "--source", SOURCE]
    if not send:
        cmd += ["--send=no"]
    p = subprocess.run(cmd + ["--"] + args, capture_output=True, text=True, timeout=300)
    if p.returncode:
        raise SystemExit(p.stderr.strip()[-600:])
    return p.stdout.strip(), p.stderr


def publish():
    s = json.load(open(f"{API}/summary.json"))
    day = int(s["generated_at"][:10].replace("-", ""))
    d = digest()
    _, err = invoke(["publish", "--day", str(day), "--digest", d, "--payments", str(s["payments"]),
                     "--usdc_stroops", str(round(s["usdc"] * 10_000_000)), "--payers", str(s["paying_accounts"]),
                     "--sellers_paid", str(s["sellers_ever_paid"])])
    tx = (re.findall(r"/tx/([0-9a-f]{64})", err) or [None])[-1]
    att = {"network": NETWORK, "contract": CONTRACT, "tx": tx, "day": day, "sha256_sellers_json": d,
           "recorded_at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")}
    json.dump(att, open(f"{API}/attestation.json", "w"), indent=1)
    print(json.dumps(att, indent=1))


def verify(day=None):
    out, _ = invoke(["get", "--day", str(day)] if day else ["latest"], send=False)
    snap = json.loads(out)
    local = digest()
    ok = snap["digest"] == local
    print(f"on-chain day {snap['day']}: digest {snap['digest']}\nlocal sellers.json:     {local}\n{'MATCH' if ok else 'MISMATCH'}")
    return ok


if __name__ == "__main__":
    if sys.argv[1:2] == ["publish"]:
        publish()
    elif sys.argv[1:2] == ["verify"]:
        sys.exit(0 if verify(sys.argv[2] if len(sys.argv) > 2 else None) else 1)
    else:
        print(__doc__)
