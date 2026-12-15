#!/usr/bin/env python3
"""Look up Halloa's eSIM Access cost for packages via POST /api/v1/open/package/list.

Auth: env vars esimAccessAccessCode and esimSecretKey (never printed).
Signature: HMAC-SHA256(key=secret, msg=timestamp + requestId + accessCode + body), hex lowercase.
Prices from the API are in 1/10000 USD (10000 = $1.00); this script converts to USD.

Examples:
  esim_cost.py --location US
  esim_cost.py --package CKH491
  esim_cost.py --location US,CA --json
  esim_cost.py --mock sample.json      # offline test against a saved response
"""
import argparse, csv, hashlib, hmac, json, os, sys, time, urllib.request, urllib.error, uuid

BASE_URL = os.environ.get("ESIM_ACCESS_BASE_URL", "https://api.esimaccess.com")
ENDPOINT = "/api/v1/open/package/list"
PRICE_UNIT = 10000  # API price unit: 1/10000 USD


def sign(timestamp, request_id, access_code, body, secret):
    msg = f"{timestamp}{request_id}{access_code}{body}".encode()
    return hmac.new(secret.encode(), msg, hashlib.sha256).hexdigest()


def fetch(payload):
    access = os.environ.get("esimAccessAccessCode")
    secret = os.environ.get("esimSecretKey")
    if not access or not secret:
        sys.exit("Missing env vars esimAccessAccessCode / esimSecretKey")
    body = json.dumps(payload, separators=(",", ":"))
    ts = str(int(time.time() * 1000))
    rid = uuid.uuid4().hex
    headers = {
        "Content-Type": "application/json",
        "RT-AccessCode": access,
        "RT-RequestID": rid,
        "RT-Timestamp": ts,
        "RT-Signature": sign(ts, rid, access, body, secret),
    }
    req = urllib.request.Request(BASE_URL + ENDPOINT, data=body.encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode(errors='replace')[:300]}")
    except urllib.error.URLError as e:
        sys.exit(f"Network error: {e.reason}")
    if not data.get("success", False):
        sys.exit(f"API error {data.get('errorCode')}: {data.get('errorMsg')}")
    return data


def usd(v):
    return None if v is None else round(v / PRICE_UNIT, 4)


def gb(volume):
    return None if volume is None else round(volume / (1024 ** 3), 2)


def rows(data):
    out = []
    for p in (data.get("obj") or {}).get("packageList") or []:
        cost, retail = usd(p.get("price")), usd(p.get("retailPrice"))
        out.append({
            "packageCode": p.get("packageCode"),
            "slug": p.get("slug"),
            "name": p.get("name"),
            "location": p.get("location"),
            "dataGB": gb(p.get("volume")),
            "days": p.get("duration"),
            "durationUnit": p.get("durationUnit"),
            "currency": p.get("currencyCode", "USD"),
            "costUSD": cost,
            "retailUSD": retail,
            "marginUSD": round(retail - cost, 4) if cost is not None and retail is not None else None,
            "rawPrice": p.get("price"),
            "rawRetailPrice": p.get("retailPrice"),
        })
    return out


def table(rs):
    if not rs:
        return "No packages found."
    cols = ["packageCode", "name", "location", "dataGB", "days", "costUSD", "retailUSD", "marginUSD"]
    short = lambda v: v if len(str(v)) <= 20 else f"{str(v)[:14]}..({str(v).count(',') + 1})"
    rs = [{**r, "location": short(r["location"])} for r in rs]
    w = {c: max(len(c), *(len(str(r[c])) for r in rs)) for c in cols}
    line = lambda r: "  ".join(str(r[c]).ljust(w[c]) for c in cols)
    return "\n".join([line({c: c for c in cols}), "  ".join("-" * w[c] for c in cols)] + [line(r) for r in rs])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--location", default="", help="ISO country code(s), comma-separated, e.g. US or US,CA")
    ap.add_argument("--package", default="", help="packageCode (or use --slug)")
    ap.add_argument("--slug", default="", help="package slug")
    ap.add_argument("--type", default="", help="BASE (default) or TOPUP")
    ap.add_argument("--iccid", default="", help="ICCID, for top-up packages of an existing eSIM")
    ap.add_argument("--json", action="store_true", help="print JSON instead of a table")
    ap.add_argument("--csv", metavar="FILE", help="write all fields to a CSV file ('-' for stdout)")
    ap.add_argument("--mock", help="read a saved API response JSON file instead of calling the API")
    a = ap.parse_args()

    if a.mock:
        with open(a.mock) as f:
            data = json.load(f)
        rs = rows(data)
    else:
        locs = [l.strip().upper() for l in a.location.split(",") if l.strip()] or [""]
        rs = []
        for loc in locs:
            payload = {"locationCode": loc, "type": a.type, "packageCode": a.package, "slug": a.slug, "iccid": a.iccid}
            rs += rows(fetch(payload))
    if a.csv:
        f = sys.stdout if a.csv == "-" else open(a.csv, "w", newline="")
        w = csv.DictWriter(f, fieldnames=list(rs[0].keys()) if rs else ["packageCode"])
        w.writeheader(); w.writerows(rs)
        if f is not sys.stdout:
            f.close(); print(f"Wrote {len(rs)} packages to {a.csv}")
        return
    print(json.dumps(rs, indent=2) if a.json else table(rs))


if __name__ == "__main__":
    main()
