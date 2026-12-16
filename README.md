# AgentPulse

A public tracker of agent payments on Stellar mainnet: x402 and MPP, the protocols AI agents use to pay for APIs per call.

> Work in progress for Stellar Hacks: Full Orbit (Dec 14–29, 2026). What is finished and what is not is listed below.

## What it measures

x402 and MPP payments on Stellar carry no on-chain tag: each one is an ordinary USDC transfer. AgentPulse finds them by joining two sources.

1. **Who sells.** The public x402 Bazaar lists paid APIs and the payment options they accept. AgentPulse keeps every resource whose option is `stellar:pubnet` and records its `payTo` address and price. Sellers cited in public source code are added with a link to the evidence.
2. **Who got paid.** For each seller address, Horizon's account history gives every USDC credit. Credits of at most 1 USDC count as per-call payments.

## First numbers (Dec 16, 2026)

| | |
|---|---|
| Stellar x402 sellers found | 12 |
| Paid endpoints they list | 2,179 |
| Sellers paid at least once | 11 |
| Per-call payments | 3,001 |
| USDC received | 38.20 |

The full table per seller is in `data/sellers.json`, and the totals and method in `data/summary.json`.

## How to run

Python 3.11+, no dependencies.

```bash
python -m agentpulse.build
```

It writes `data/sellers.json` and `data/summary.json`.

## Status

- [x] Seller discovery from the x402 Bazaar
- [x] Payment history per seller from Horizon
- [ ] Separate Soroban USDC `transfer` payments from classic payments to the same address
- [ ] Dashboard
- [ ] Public API
- [ ] On-chain snapshot attestation
