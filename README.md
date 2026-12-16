# AgentPulse

A public tracker of agent payments on Stellar mainnet: x402 and MPP, the protocols AI agents use to pay for APIs per call.

**Live dashboard: https://emart29.github.io/agentpulse/** · API: [`summary.json`](https://emart29.github.io/agentpulse/api/v1/summary.json), [`sellers.json`](https://emart29.github.io/agentpulse/api/v1/sellers.json)

> Work in progress for Stellar Hacks: Full Orbit (Dec 14–29, 2026). What is finished and what is not is listed below.

## What it measures

x402 and MPP payments on Stellar carry no on-chain tag. Each one is a Soroban call to the USDC Stellar Asset Contract's `transfer` function, usually submitted by a facilitator rather than the payer. AgentPulse finds them by joining two sources.

1. **Who sells.** The public x402 Bazaar lists paid APIs and the payment options they accept. AgentPulse keeps every resource whose option is `stellar:pubnet` and records its `payTo` address and price. Sellers cited in public source code are added with a link to the evidence.
2. **Who got paid.** For each seller address, Horizon's payment history gives every USDC amount it received. A payment counts when it came from a call to the USDC contract's `transfer` and was at most 1 USDC. Classic USDC payments to the same address are wallet transfers and are counted apart.

## Numbers (Dec 16, 2026)

| | |
|---|---|
| Stellar x402 sellers found | 12 |
| Paid endpoints they list | 2,182 |
| Sellers paid at least once | 10 |
| Agent payments | 2,907 |
| USDC received | 30.15 |
| Paying accounts | 46 |
| Payments submitted by a relayer, not the payer | 100% |
| First payment | April 10, 2026 |

Per seller, the largest are the MPP Router (1,746 payments, 23.33 USDC, 26 payers) and agent402.tools (733 payments, 4.38 USDC, 15 payers). Separating contract transfers from classic payments matters: 72 of agentpay.tools' 91 small USDC credits were classic wallet payments, not agent payments.

The full table per seller is in `data/sellers.json`, and the totals, daily series and method in `data/summary.json`.

## How to run

Python 3.11+, no dependencies.

```bash
python -m agentpulse.build
```

It writes `data/sellers.json` and `data/summary.json`, and the public API files under `docs/api/v1/`. To view the dashboard locally:

```bash
python -m http.server -d docs 8000
```

Then open http://localhost:8000.

## Status

- [x] Seller discovery from the x402 Bazaar
- [x] Payment history per seller from Horizon
- [x] Separate Soroban USDC `transfer` payments from classic payments to the same address, and count payers
- [x] Dashboard: `docs/index.html`, served by GitHub Pages
- [x] Public API: static JSON under `docs/api/v1/`
- [x] Daily update by GitHub Actions (`.github/workflows/update.yml`)
- [x] On-chain snapshot attestation (Soroban contract on testnet)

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
