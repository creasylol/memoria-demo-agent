#!/bin/sh
# Replay TB-N06 failing calls against Timotheia API (read-only template validation, no funds)
echo "== 1. Ethereum mainnet arbiter escrow =="
curl -s -X POST https://api.timotheia.com/api/v1/templates -H 'Content-Type: application/json' \
 -d '{"template":"arbiter_escrow","chain":"ethereum","payer":"0x50dbb5fcb0df22f5f28286f914fbd18b0d2b8e00","payee":"0x50dbb5fcb0df22f5f28286f914fbd18b0d2b8e01","amount":"20","arbiter":"0x50dbb5fcb0df22f5f28286f914fbd18b0d2b8e02"}'
echo; echo "== 2. BTC payAsset on Base DvP =="
curl -s -X POST https://api.timotheia.com/api/v1/templates -H 'Content-Type: application/json' \
 -d '{"template":"delivery_vs_payment","chain":"base","buyer":"0x50dbb5fcb0df22f5f28286f914fbd18b0d2b8e00","seller":"0x50dbb5fcb0df22f5f28286f914fbd18b0d2b8e01","sellToken":"0x2260FAC5E5542a773Aa44fBCfeDf7C193bc2C599","sellAmount":"0.001","payAmount":"20","payAsset":"btc"}'
echo
