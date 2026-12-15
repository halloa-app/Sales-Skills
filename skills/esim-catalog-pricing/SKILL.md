---
name: esim-catalog-pricing
description: Reprice Halloa's eSIM catalog against live eSIM Access costs and Airalo retail, and produce an import-ready CSV for admin.halloa.app. Use when asked to update eSIM prices, check eSIM margins, compare eSIM prices with Airalo, or fix refused catalog import rows.
---

# eSIM Catalog Pricing (Halloa)

End-to-end flow to reprice the eSIM catalog and import it on **admin.halloa.app → Catalog**.

## Steps
1. **Fresh export.** Ask Cfir for a fresh catalog export from admin.halloa.app. Import is a **full replace**: any plan missing from the file is switched off. Never import only new rows.
2. **Live costs.** `python3 skills/esim-cost-lookup/scripts/esim_cost.py --csv costs.csv` (needs `esimAccessAccessCode`, `esimSecretKey`, host api.esimaccess.com).
3. **Airalo prices.** Use the latest `airalo-prices-YYYY-MM-DD.csv` (project files `esim/` or Drive Halloa Internal / Marketing). Refresh with the airalo-price-scrape skill if older than a week.
4. **Reprice.**
   ```bash
   python3 skills/esim-catalog-pricing/scripts/catalog_pricing.py \
     --catalog export.csv --costs costs.csv --airalo airalo.csv \
     --out esim-catalog-import.csv --report pricing-report.csv
   ```
5. **Review** the report: price increases, rows on the fee floor, paused rows. Send Cfir the import file + 2-line summary.
6. **Always update the Drive comparison sheet** after every catalog update (Cfir, 2026-12-15): [Halloa eSIM vs Competitors – Price Comparison](https://docs.google.com/spreadsheets/d/1ggLDoEDbIZbtKQMAjqOxj0QhW5oninzzwVqe83-F1NA/edit?gid=1418262887), tab "Comparison". Use `scripts/sheet_update.py` (steps in its docstring): write C (Halloa price), D (our cost), I (Airalo price, exact matches only) and Q (match); clear stale Airalo "closest" notes in O; never overwrite formula columns or the Summary tab. Read Summary back and report the new counts.
7. **Refused rows** after import: see the table below, fix, and re-send the **whole** file.

## Pricing rules (Cfir, 2026-12-15)
| Case | Price |
|---|---|
| Airalo sells the same plan (same country/region, GB and days; or unlimited + days) | 12% below Airalo, rounded down to .x9 |
| No exact Airalo match | 12% below the cheapest Airalo plan at least as good (data ≥, days ≥, same place); if none, cost × 1.5 rounded up to .99 |
| Ladder | in one destination and type, a plan costs more than every smaller tier and less than every bigger tier; on a clash lower the smaller plan to bigger − $1 (if above floor), else raise the bigger |
| Price not above cost + fee (2.7% + $0.30, rounded up to the cent) | lowest .x9 that leaves at least $0.05 |
| Floor above $200 | set "Halloa on sale" = No (never delete rows) |

Cost = live eSIM Access `price` / 10000. Unlimited plans use a 1-day "FUP1Mbps" pass: cost = daily × days.
Day passes come as "xGB/Day FUP1Mbps" (1 Mbps after the daily cap) or plain "xGB/Day" (512 Kbps after the cap, per the catalog). Both are valid for Unlimited plans; set "FUP speed after cap" to match.

## Catalog file rules
- Keep the header and column order exactly. LF line endings, plain 2-decimal numbers (4.99, no $).
- `Halloa on sale` is exactly `Yes` or `No`. Product IDs: lowercase, digits, `_`, unique, never changed.
- Regions (Country cell / Continent cell): Global/Global, Europe/Europe, Asia/Asia, Middle East/Middle East, Africa/Africa, North America/North America, South America/South America, Caribbean/South America, Oceania/Oceania. No other names.
- **All plans under one region must cover the same countries** (Europe 41, Asia 20, Middle East 12, Global ~117). A pack with a different country list makes every row of that region fail. New regions or families need dev.
- Airalo region mapping used for comparison: South America→Latin America, Caribbean→Caribbean Islands, Middle East→Middle East and North Africa (coverage differs; treat as indicative).

## Refused-row fixes
| Message | Fix |
|---|---|
| Unknown country or region | Spelling, or mixed pack families under one region |
| Unknown region | Use an exact region name |
| A cell is too long or has a control character | CRLF line endings or long notes: write LF, shorten notes |
| Price is not above cost + fees | Raise to the fee floor |
| Supplier pack missing | Pick another package or set No |
| Duplicate product id / Missing field | Make unique / fill it |

## How to answer
Short. Lead with counts (plans changed, up/down, at floor, paused) and attach the import file.
