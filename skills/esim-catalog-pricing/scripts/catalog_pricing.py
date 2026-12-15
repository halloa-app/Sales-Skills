#!/usr/bin/env python3
"""Reprice the Halloa eSIM catalog for import on admin.halloa.app (Catalog page).

Inputs:
  --catalog  fresh export of the catalog CSV (all rows; import is a full replace)
  --costs    eSIM Access cost CSV from esim_cost.py --csv (live wholesale)
  --airalo   Airalo retail CSV (airalo-price-scrape skill; columns scope, location, data_mb, is_unlimited, days, price)
Outputs:
  --out      import-ready CSV (same header, LF line endings, 2-decimal prices)
  --report   per-row report (airalo price, cost, old/new price, margin, rule)

Rules (Cfir, 2026-12-15):
  1. Wholesale = live package cost; Unlimited plans on a 1-day pass = daily cost x days.
  2. Airalo has the same plan (same country/region, same GB and days, or unlimited + days):
     price = 12% below Airalo, rounded down to .x9.
  3. No exact Airalo match: 12% below the cheapest Airalo plan that is at least as good (same place, data >= ours,
     days >= ours; unlimited vs unlimited), marked "vs bigger Airalo plan". If none: cost x 1.5, rounded up to .99.
  3b. Ladder: within one destination and type, a plan costs more than every smaller tier and less than every bigger
      tier. On a clash lower the smaller plan to bigger - $1 if it clears the floor, else raise the bigger one.
  4. Floor: price must exceed cost + payment fee (2.7% + $0.30); else lowest .x9 that does.
  5. Cap $200: if the floor is above 199.99 the row is set to "No" (paused, never deleted).
"""
import argparse, collections, csv, math, re, sys

FEE_PCT, FEE_FIX, CAP, UNDERCUT, MARKUP = 0.027, 0.30, 199.99, 0.88, 1.5
COUNTRY_ALIASES = {"china mainland": "china", "hong kong (china)": "hong kong", "macao (china)": "macao"}
REGION_TO_AIRALO = {
    "Europe": "Europe", "Asia": "Asia", "North America": "North America",
    "South America": "Latin America", "Caribbean": "Caribbean Islands",
    "Middle East": "Middle East and North Africa", "Africa": "Africa", "Oceania": "Oceania",
}
REGIONS = set(REGION_TO_AIRALO) | {"Global"}


def ok(price, cost):
    # fee rounded up to the cent; keep at least 5 cents of margin (importer rejected sub-cent margins)
    fee = math.ceil(round((price * FEE_PCT + FEE_FIX) * 100, 6)) / 100
    return round(price - fee - cost, 2) >= 0.05


def floor_price(cost):
    p = math.ceil((cost + FEE_FIX) / (1 - FEE_PCT) * 10) / 10 - 0.01
    while not ok(p, cost):
        p += 0.10
    return round(p, 2)


def plan_key(plan):
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*GB\s*/\s*(\d+)\s*d", plan, re.I)
    if m:
        return float(m.group(1)), int(m.group(2))
    u = re.match(r"\s*Unlimited\s+(\d+)\s+days", plan, re.I)
    if u:
        return "U", int(u.group(1))
    return None


def load_airalo(path):
    idx = collections.defaultdict(list)
    for r in csv.DictReader(open(path)):
        if r["scope"] not in ("country", "region"):
            continue
        data = "U" if r["is_unlimited"] == "1" else round(int(r["data_mb"] or 0) / 1024, 1)
        idx[(r["scope"], r["location"].lower(), data, int(r["days"]))].append(float(r["price"]))
    return idx


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--costs", required=True)
    ap.add_argument("--airalo", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--report")
    a = ap.parse_args()

    costs = {r["packageCode"]: r for r in csv.DictReader(open(a.costs))}
    air = load_airalo(a.airalo)
    rd = csv.DictReader(open(a.catalog))
    cols, rows = rd.fieldnames, list(rd)
    report, stats = [], collections.Counter()

    for r in rows:
        key = plan_key(r["Plan"])
        pkg = costs.get(r["Package ID"])
        if not pkg or not key:
            stats["skipped (no package / bad plan)"] += 1
            continue
        cost = float(pkg["costUSD"])
        if key[0] == "U" and pkg["days"] == "1":
            cost *= key[1]
        cost = round(cost, 2)
        country = r["Country"]
        if country in REGIONS:
            akey = ("region", REGION_TO_AIRALO.get(country, "").lower())
        else:
            akey = ("country", COUNTRY_ALIASES.get(country.lower(), country.lower()))
        a_prices = air.get(akey + (key[0], key[1]))
        airalo = min(a_prices) if a_prices else None
        dom = None
        if not airalo:
            cands = [min(v) for (sc, loc, d, dd), v in air.items() if (sc, loc) == akey and dd >= key[1]
                     and ((key[0] == "U" and d == "U") or (key[0] != "U" and d != "U" and d >= key[0]))]
            dom = min(cands) if cands else None
        old = float(r["Launch list retail (USD)"] or 0)
        if airalo:
            price, rule = math.floor(airalo * UNDERCUT * 10) / 10 - 0.01, "12% below Airalo"
        elif dom:
            price, rule = math.floor(dom * UNDERCUT * 10) / 10 - 0.01, "vs bigger Airalo plan"
        else:
            price, rule = math.ceil(cost * MARKUP) - 0.01, "cost x 1.5"
        if not ok(price, cost):
            price, rule = floor_price(cost), "floor: cost + fees"
        price = round(price, 2)
        if price > CAP:
            r["Halloa on sale"], rule = "No", "paused: above $200 cap"
            price = CAP
        r["Wholesale (USD)"], r["Launch list retail (USD)"] = f"{cost:.2f}", f"{price:.2f}"
        stats[rule] += 1
        net = price * (1 - FEE_PCT) - FEE_FIX
        r["_key"] = (country, key)
        report.append({"Halloa product ID": r["Halloa product ID"], "Country": country, "Plan": r["Plan"],
                       "Cost": cost, "Airalo": airalo or dom or "", "Old price": old, "New price": price,
                       "Margin % after fees": round((net - cost) / price * 100, 1), "Rule": rule})

    # ladder (Cfir, 2026-12-15): every plan sits strictly between its tiers in the same destination and type:
    # more than any smaller plan, less than any bigger plan. On a clash, first lower the smaller plan to
    # bigger - $1 if that still clears the fee floor; otherwise raise the bigger plan to smaller + $1.
    rep = {x["Halloa product ID"]: x for x in report}
    costs_by_id = {x["Halloa product ID"]: x["Cost"] for x in report}

    def smaller(a, b):  # a is a lower tier than b
        (da, ta), (db, tb) = a, b
        if (da == "U") != (db == "U") or (da, ta) == (db, tb):
            return False
        return ta <= tb and (da == "U" or da <= db)

    live = [r for r in rows if "_key" in r and r["Halloa on sale"] == "Yes"]
    for _ in range(20):
        changed = False
        for lo in live:
            for hi in live:
                if lo is hi or lo["_key"][0] != hi["_key"][0] or not smaller(lo["_key"][1], hi["_key"][1]):
                    continue
                plo, phi = float(lo["Launch list retail (USD)"]), float(hi["Launch list retail (USD)"])
                if plo < phi:
                    continue
                cand = round(phi - 1.0, 2)
                if cand > 0 and ok(cand, costs_by_id[lo["Halloa product ID"]]):
                    lo["Launch list retail (USD)"] = f"{cand:.2f}"; x = rep[lo["Halloa product ID"]]
                else:
                    hi["Launch list retail (USD)"] = f"{plo + 1.0:.2f}"; x = rep[hi["Halloa product ID"]]
                x["New price"] = float(lo["Launch list retail (USD)"]) if x is rep[lo["Halloa product ID"]] else float(hi["Launch list retail (USD)"])
                if "ladder" not in x["Rule"]:
                    x["Rule"] += " + ladder"
                stats["ladder fix"] += 1; changed = True
        if not changed:
            break
    for r in rows:
        r.pop("_key", None)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator="\n")
        w.writeheader(); w.writerows(rows)
    if a.report:
        with open(a.report, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(report[0].keys()), lineterminator="\n")
            w.writeheader(); w.writerows(report)
    print(f"{len(rows)} rows -> {a.out}")
    for k, v in stats.most_common():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
