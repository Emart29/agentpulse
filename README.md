# AgentPulse

**How much do AI agents actually pay for APIs on Stellar?** AgentPulse measures it: every x402 and MPP payment to a known seller on Stellar mainnet, counted from public data, updated daily, with each day's numbers fingerprinted on-chain.

**Live dashboard: https://emart29.github.io/agentpulse/** · API: [`summary.json`](https://emart29.github.io/agentpulse/api/v1/summary.json) · [`sellers.json`](https://emart29.github.io/agentpulse/api/v1/sellers.json)

## The problem

Stellar shipped agent payments in 2026: x402 and MPP let an AI agent pay an API per call in USDC. Nobody can say how much they are used. Public trackers don't count them, and on-chain they have no tag of their own: an x402 payment is an ordinary call to the USDC contract's `transfer`, submitted by a facilitator. So builders, the ecosystem team and anyone deciding whether to sell an API over x402 on Stellar are guessing.

## What AgentPulse found (as of Dec 16, 2026)

- **2,907 agent payments, 30.15 USDC**, from **46 paying accounts** to **10 sellers**, since the first one on April 10, 2026. The median payment is **0.005 USDC**.
- **Listed is not paid.** 12 sellers offer Stellar as a payment option for **2,179 endpoints**. 2 of the 12 have never been paid.
- **More agents, fewer payments.** In the last 30 days **24 accounts** paid, up 60% from 15, while payments fell 60%, from 1,041 to 417. Paying accounts per month grew from 4 in April to 25 in November.
- **Concentrated.** The top 3 accounts made **46%** of all payments, and **42 of 46** accounts have paid only one seller.
- **All relayed.** 100% of payments were submitted by an account other than the payer, as x402 facilitators do.
- **Wallet transfers are not agent payments.** Of 91 small USDC credits to agentpay.tools, 72 were classic wallet payments. Counting by amount alone would overstate its agent usage nearly fivefold.

The numbers update every morning; the dashboard always shows the current ones.

## Who it is for

- **API sellers** deciding whether to accept x402 on Stellar, and checking how they compare.
- **Facilitators and wallet teams** who need adoption numbers they can cite.
- **The Stellar ecosystem**, which has no public count of agent payments today.
- **Developers**, through a free JSON API and a method they can audit and reuse.

## How it works

1. **Who sells.** The public [x402 Bazaar](https://api.cdp.coinbase.com/platform/v2/x402/discovery/resources) lists over 52,000 paid resources and the payment options each accepts. AgentPulse keeps every one whose option is `stellar:pubnet` and records its `payTo` address and price. Sellers cited in public source code (the MPP Router, and the StellarExpert API, which itself charges 0.01 USDC per call over x402) are added with a link to the evidence.
2. **Who got paid.** For each seller address, Horizon's payment history lists every USDC amount it received. A payment counts when it came from a Soroban call to the USDC Stellar Asset Contract's `transfer` (`CCW67TSZ…MI75`) and was at most 1 USDC. Classic USDC payments to the same address are wallet transfers and are counted separately.
3. **Every day.** A GitHub Action rebuilds the data at 05:17 UTC, publishes the API files, archives the day's `sellers.json` and records its SHA-256 on Stellar.

Code: `agentpulse/bazaar.py` (discovery), `agentpulse/horizon.py` (classification), `agentpulse/build.py` (dataset, story figures, API), `agentpulse/attest.py` (on-chain snapshot), `contracts/attest` (Soroban contract), `docs/index.html` (dashboard).

## On-chain proof

Each day's `sellers.json` is archived as `docs/api/v1/snapshots/<YYYYMMDD>.json`, and its SHA-256 and totals are recorded in a Soroban contract, so nobody, including us, can quietly change published numbers later.

| | |
|---|---|
| Contract (testnet) | [`CAYYVHBRSOMMJHEQQYY5GTSIJANHTJVSLWIYJZ2BEGUEAAXSGX2YGS7Q`](https://stellar.expert/explorer/testnet/contract/CAYYVHBRSOMMJHEQQYY5GTSIJANHTJVSLWIYJZ2BEGUEAAXSGX2YGS7Q) |
| Deploy tx | [`e7fa95ca…`](https://stellar.expert/explorer/testnet/tx/e7fa95caf279b5d000837745ea4091544ed016cdf6260630e688b211b5f029a1) |
| First snapshot (Dec 16, 2026) | [`219b3a34…`](https://stellar.expert/explorer/testnet/tx/219b3a34f6fec5ad302e9639948a08656bbe48beb454525940d4755dc4e46685) |

Source: `contracts/attest` (Soroban SDK 30.0.0, 4 tests: `cargo test` in that folder). Snapshots are write-once per day, days must increase, and only the publisher can write. To check the current data against the chain (needs the Stellar CLI, no key):

```bash
python -m agentpulse.attest verify
```

It hashes the archived snapshot of the latest on-chain day and prints `MATCH` when it equals the digest stored on-chain. Add a day (`verify 20261216`) to check an older one.

## How to run

Python 3.11+ with no dependencies for the dataset; the Stellar CLI 30.0.1 for the on-chain steps.

```bash
python -m agentpulse.build                 # dataset + API files under docs/api/v1
python -m http.server -d docs 8000         # dashboard at http://localhost:8000
python -m agentpulse.attest verify         # check the latest snapshot against the chain
(cd contracts/attest && cargo test)        # contract tests
```

No environment variables or keys are needed to build or verify. Publishing a snapshot needs the publisher key, which lives only in a GitHub Actions secret.

## API

Static JSON, regenerated daily, free to use:

| File | Contents |
|---|---|
| `api/v1/summary.json` | Totals, last 30 days vs previous 30, agent figures, monthly and daily series, method |
| `api/v1/sellers.json` | One row per seller: address, hosts, endpoints listed, payments, USDC, payers, first and last payment |
| `api/v1/sellers/<address>.json` | One seller in full, with its listed endpoints, prices and daily payments |
| `api/v1/attestation.json` | The latest on-chain snapshot: contract, transaction, day, SHA-256 |
| `api/v1/snapshots/<YYYYMMDD>.json` | The exact file each day's on-chain digest was computed from |

## Limits

- **Coverage.** Only sellers listed in the x402 Bazaar or cited in public source are counted. A seller that is in neither is missed, so these numbers are a floor.
- **The 1 USDC threshold.** A contract transfer of at most 1 USDC to a seller is counted as an agent payment. A human could make such a transfer too; this cannot be told apart from public data.
- **MPP sessions.** Payment-channel settlements (MPP sessions) are not counted yet; only per-call transfers are.
- **Testnet attestation.** The snapshot contract runs on testnet. The data it attests is mainnet data.
- **History depth.** Horizon pages are read up to 12,000 payments per seller, far above any seller today.

## Built during Stellar Hacks: Full Orbit

All code in this repository was written from December 14, 2026, for Stellar Hacks: Full Orbit.
