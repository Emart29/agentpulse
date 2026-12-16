# AgentPulse

A public tracker of agent payments on Stellar mainnet: x402 and MPP, the protocols AI agents use to pay for APIs per call.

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
- [ ] On-chain snapshot attestation
