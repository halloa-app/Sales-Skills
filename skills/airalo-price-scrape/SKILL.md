---
name: airalo-price-scrape
description: Scrape Airalo's public retail eSIM prices (every country, regional and global package, USD) into a CSV. Use for competitor price checks, "what does Airalo charge", or comparing our eSIM Access cost/retail to Airalo.
---

# Airalo retail price scrape

Pulls the public JSON that airalo.com's own pages use. No API key, no login.

## Endpoints (public, as of 2026-12)
- `GET https://www.airalo.com/api/v4/countries` – list (~200 countries)
- `GET https://www.airalo.com/api/v4/countries/{slug}` – country + `packages[]`
- `GET https://www.airalo.com/api/v4/regions` – list (~10 regions)
- `GET https://www.airalo.com/api/v4/regions/{slug}` – region + `packages[]`
- `GET https://www.airalo.com/api/v4/regions/world` – Global plans

Send `Accept: application/json`. Prices come back in USD by default (`price.amount`).

## Run
airalo.com sits behind Cloudflare. Plain scripts may get a 403 challenge.

1. **Python (try first):** `python3 skills/airalo-price-scrape/scripts/airalo_prices.py -o airalo.csv`
2. **Browser fallback (always works):** open any airalo.com page, paste
   `scripts/airalo_prices_browser.js` into DevTools console. It downloads `airalo-prices-YYYY-MM-DD.csv`.

Both wait ~350 ms between requests (≈215 requests, ~2-4 min). Don't run more than once a day.

## CSV columns
`scope` (country/region/global), `location_slug`, `location`, `countries_covered`, `package_id`, `package_slug`,
`title`, `data`, `data_mb` (-1 = unlimited), `is_unlimited`, `days`, `voice_min`, `sms`, `price`, `currency`,
`operator`, `plan_type`, `operator_type`, `package_type`, `in_stock`, `networks`.

## Compare with our cost
Join on country + days + data_mb with the `esim-cost-lookup` output to see cost vs Airalo price.
Use `price / (data_mb/1024)` for $/GB.
