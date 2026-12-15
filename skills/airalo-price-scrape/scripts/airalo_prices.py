#!/usr/bin/env python3
"""Scrape Airalo public retail eSIM prices to CSV (stdlib only)."""
import argparse, csv, json, sys, time, urllib.request, urllib.error

BASE = "https://www.airalo.com/api/v4"
HDRS = {"Accept": "application/json",
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"}
COLS = ["scope", "location_slug", "location", "countries_covered", "package_id", "package_slug", "title", "data",
        "data_mb", "is_unlimited", "days", "voice_min", "sms", "price", "currency", "operator", "plan_type",
        "operator_type", "package_type", "in_stock", "networks"]


def get(path, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers=HDRS), timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 403:
                sys.exit("403 from airalo.com (Cloudflare). Use scripts/airalo_prices_browser.js instead.")
            if e.code == 404:
                return None
            time.sleep(5 if e.code == 429 else 2)
        except Exception:
            time.sleep(2)
    print(f"failed: {path}", file=sys.stderr)
    return None


def rows(scope, d):
    for p in d.get("packages") or []:
        o = p.get("operator") or {}
        yield [scope, d["slug"], d.get("title_en") or d.get("title"),
               len(o.get("countries") or []) or (1 if scope == "country" else ""),
               p.get("id"), p.get("slug"), p.get("title_en") or p.get("title"), p.get("data_en") or p.get("data"),
               p.get("amount"), int(bool(p.get("is_unlimited"))), p.get("day"), p.get("voice") or "",
               p.get("text") or "", (p.get("price") or {}).get("amount"),
               ((p.get("price") or {}).get("currency") or {}).get("code"), o.get("title"), o.get("plan_type"),
               o.get("type"), p.get("type"), int(bool(p.get("is_stock"))),
               "; ".join(f"{n.get('network')} {n.get('service_type')}" for n in o.get("networks") or [])]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-o", "--out", default="airalo-prices.csv")
    ap.add_argument("--delay", type=float, default=0.35)
    a = ap.parse_args()
    jobs = [("country", f"/countries/{c['slug']}") for c in get("/countries") or []]
    jobs += [("region", f"/regions/{r['slug']}") for r in get("/regions") or []]
    jobs.append(("global", "/regions/world"))
    n = 0
    with open(a.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(COLS)
        for i, (scope, path) in enumerate(jobs, 1):
            d = get(path)
            if d:
                for r in rows(scope, d):
                    w.writerow(r); n += 1
            print(f"\r{i}/{len(jobs)} {n} packages", end="", file=sys.stderr)
            time.sleep(a.delay)
    print(f"\nwrote {n} rows to {a.out}", file=sys.stderr)


if __name__ == "__main__":
    main()
