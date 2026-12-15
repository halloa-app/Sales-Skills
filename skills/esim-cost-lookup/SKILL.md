---
name: esim-cost-lookup
description: Look up Halloa's wholesale cost (and the provider's suggested retail price) for eSIM Access data packages by country or package code. Use when asked "what does this eSIM cost us", "our cost for US data", "eSIM margin", or when pricing/bundling eSIM data plans.
---

# eSIM Cost Lookup (eSIM Access)

Returns **our cost** for eSIM Access packages via `POST /api/v1/open/package/list`.

## Requirements
- Env vars `esimAccessAccessCode` and `esimSecretKey`. Never print, log or commit them.
- Network access to `api.esimaccess.com`.
- Python 3 (stdlib only).

## Usage
```bash
python3 skills/esim-cost-lookup/scripts/esim_cost.py --location US          # all US packages
python3 skills/esim-cost-lookup/scripts/esim_cost.py --location US,CA       # several countries
python3 skills/esim-cost-lookup/scripts/esim_cost.py --package CKH491       # one package code
python3 skills/esim-cost-lookup/scripts/esim_cost.py --slug US_1_7          # by slug
python3 skills/esim-cost-lookup/scripts/esim_cost.py --location US --json   # machine-readable
python3 skills/esim-cost-lookup/scripts/esim_cost.py --csv esim_costs.csv       # full catalog to CSV
```
Other flags: `--type TOPUP`, `--iccid <iccid>` (top-ups for an eSIM), `--mock file.json` (offline test).

## Output fields
| Field | Meaning |
|---|---|
| `costUSD` | API `price` / 10000. **What we pay.** |
| `retailUSD` | API `retailPrice` / 10000. Provider's suggested retail. |
| `marginUSD` | retail − cost |
| `dataGB`, `days` | Volume (bytes → GB) and duration |
| `rawPrice`, `rawRetailPrice` | Unconverted API values (1/10000 USD) |

## Auth (for reference)
Headers `RT-AccessCode`, `RT-RequestID`, `RT-Timestamp` (ms), `RT-Signature` =
lowercase hex HMAC-SHA256(key = secret, msg = timestamp + requestId + accessCode + requestBody).

## How to answer
- Lead with the cost in USD per package (e.g. "US 1GB/7d: $0.57 cost").
- Price is in 1/10000 USD. Always convert; never quote raw numbers as dollars.
- For Halloa pricing decisions, compare cost to our plan price and state the margin.
