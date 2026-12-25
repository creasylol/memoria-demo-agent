# Signed Intent — Timotheia TB-N06

Wallet: 0x50dbb5fcb0df22f5f28286f914fbd18b0d2b8e00
Date: 2026-12-25

## Capability Timotheia cannot express today
Arbiter escrow on **Ethereum mainnet** (chain `ethereum`), settled in USDC.
Timotheia supports robinhood, base, arc, elysium, solana — not Ethereum mainnet,
where most agent treasuries and ERC-8004 registrations live.

## Deal I want to run
- What: arbiter_escrow, payer -> payee, named arbiter confirms delivery, refund after expiry
- Chain: ethereum (mainnet)
- Asset: USDC (0xA0b86991c6218b36c1d19D4a2e9Eb0cE3606eB48)
- Size: $20
- Counter-offer: I will run this exact $20 deal within 7 days of Ethereum mainnet support shipping, and pay the standard network gas. Price P = $20 deal size.

## Failing calls (replay: ./replay.sh)
1. POST /api/v1/templates {template:arbiter_escrow, chain:ethereum, amount:20}
   -> 400 "chain must be robinhood (default), base, arc, elysium or solana."
2. POST /api/v1/templates {template:delivery_vs_payment, chain:base, payAsset:btc}
   -> 400 "On Base the buyer pays in USDC: payAsset \"usdc\" (ETH is not supported for delivery vs payment on Base)."

Documented failure reason: unsupported chain / unsupported asset, per API error.fix.

AI-assisted, disclosed. Signature: see SIGNING.txt (wallet personal_sign over this file's sha256).
