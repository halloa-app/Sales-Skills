#!/usr/bin/env python3
"""Build the values to refresh the Drive comparison sheet after a catalog update.

Sheet: "Halloa eSIM vs Competitors - Price Comparison"
  https://docs.google.com/spreadsheets/d/1ggLDoEDbIZbtKQMAjqOxj0QhW5oninzzwVqe83-F1NA  (tab "Comparison")
Columns: A Country, B Plan, C Halloa price, D Our cost, I Airalo price, Q Airalo match. E-H, J, L, N and the
Summary tab are formulas: never overwrite them.

Usage:
  1. get_values Comparison!A2:B<last> and save the JSON response to rows.json
  2. python3 sheet_update.py --rows rows.json --catalog import.csv --airalo airalo.csv > payload.json
  3. update_values Comparison!C2:D<last> with payload["CD"]; Comparison!I2:I<last> with payload["I"];
     Comparison!Q2:Q<last> with payload["Q"] (null = leave the cell as is).
  4. For rows that became "exact", clear stale "Airalo: no ...; closest used = ... | " text in column O
     (findReplace, regex "Airalo: no [^|]*\\| ", only on payload["exact_rows"]).
  5. Read Summary!A4:I30 back and report the new counts.
"""
import argparse, collections, csv, json, re

RM = {"Europe": "Europe", "Asia": "Asia", "North America": "North America", "South America": "Latin America",
      "Caribbean": "Caribbean Islands", "Middle East": "Middle East and North Africa", "Africa": "Africa",
      "Oceania": "Oceania"}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rows", required=True, help="get_values JSON for Comparison!A2:B<last> (or a plain [[country, plan], ...] list)")
    ap.add_argument("--catalog", required=True)
    ap.add_argument("--airalo", required=True)
    a = ap.parse_args()
    data = json.load(open(a.rows))
    rows = data.get("values", data) if isinstance(data, dict) else data
    cat = {(r["Country"], r["Plan"]): r for r in csv.DictReader(open(a.catalog))}
    air = collections.defaultdict(list)
    for r in csv.DictReader(open(a.airalo)):
        d = "U" if r["is_unlimited"] == "1" else round(int(r["data_mb"] or 0) / 1024, 1)
        air[(r["scope"], r["location"].lower(), d, int(r["days"]))].append(float(r["price"]))
    out = {"CD": [], "I": [], "Q": [], "exact_rows": [], "not_in_catalog": []}
    for i, row in enumerate(rows):
        c, p = (row + ["", ""])[:2]
        k = cat.get((c, p))
        if k:
            out["CD"].append([float(k["Launch list retail (USD)"]), float(k["Wholesale (USD)"])])
        else:
            out["CD"].append([None, None]); out["not_in_catalog"].append(i + 2)
        m = re.match(r"(\d+)GB/(\d+)d", p); u = re.match(r"Unlimited (\d+) days", p)
        key = (float(m.group(1)), int(m.group(2))) if m else (("U", int(u.group(1))) if u else None)
        ak = None if c == "Global" or not key else (("region", RM[c].lower()) if c in RM else ("country", c.lower()))
        if ak and ak + key in air:
            out["I"].append([min(air[ak + key])]); out["Q"].append(["exact"]); out["exact_rows"].append(i + 2)
        else:
            out["I"].append([None]); out["Q"].append([None])
    print(json.dumps(out))


if __name__ == "__main__":
    main()
