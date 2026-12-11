"""
Small Scale Licence (Tarkwa District) dataset builder
Ghana Mining Repository: https://ghana.revenuedev.org

Stage 1  scrape : open each licence page in a browser, save the raw text of the
                  General tab and the Map tab (GIS beacons). Resumable.
Stage 2  build  : parse the raw files into
                    ssml_tarkwa_licences.csv   (one row per licence)
                    ssml_tarkwa_beacons.csv    (one row per beacon, DMS + decimal)
                    ssml_tarkwa_polygons.geojson (polygon built from the beacons)

Setup:   pip install playwright pandas geopandas shapely
         playwright install chromium

Usage:   python ssml_tarkwa.py test "SSML-T2 17/2025"   # scrape ONE licence, print parse
         python ssml_tarkwa.py discover                 # find ALL codes on the site's licence list
         python ssml_tarkwa.py scrape                   # scrape all codes
         python ssml_tarkwa.py build                    # parse -> CSV + GeoJSON
         python ssml_tarkwa.py check                    # quality report
"""
import json, re, sys, time
from collections import OrderedDict
from pathlib import Path
from urllib.parse import quote

BASE = "https://ghana.revenuedev.org/license/"
RAW = Path("data/raw/ssml_tarkwa")
OUT = Path("data/processed")
BULK = "active_licences.geojson"      # bulk file you downloaded earlier
DISCOVERED = "discovered_codes.txt"   # written by the discover command
EXPECTED = 79                         # number of Tarkwa small-scale licences you expect
EXTRA = "extra_codes.txt"             # optional: one code per line (see notes)
DELAY = 1.5
HEADLESS = False   # site may block headless browsers; set True only if this works headless
WAIT_MS = 45000
REGISTER = "Small Scale Licence (Tarkwa District)"


# 75 active SSML-T licences taken from the bulk GeoJSON, so the script works even
# if the GeoJSON file is not in this folder.
KNOWN_CODES = [
    'SSML-T2 10/2024',
    'SSML-T2 10/2025',
    'SSML-T2 11/2024',
    'SSML-T2 11/2025',
    'SSML-T2 13/2024',
    'SSML-T2 14/2024',
    'SSML-T2 15/2024',
    'SSML-T2 16/2024',
    'SSML-T2 17/2024',
    'SSML-T2 17/2025',
    'SSML-T2 18/2024',
    'SSML-T2 18/2025',
    'SSML-T2 19/2024',
    'SSML-T2 19/2025',
    'SSML-T2 2/2022',
    'SSML-T2 2/2024',
    'SSML-T2 2/2025',
    'SSML-T2 20/2024',
    'SSML-T2 20/2025',
    'SSML-T2 21/2024',
    'SSML-T2 21/2025',
    'SSML-T2 22/2024',
    'SSML-T2 22/2025',
    'SSML-T2 23/2024',
    'SSML-T2 24/2024',
    'SSML-T2 25/2024',
    'SSML-T2 26/2024',
    'SSML-T2 27/2024',
    'SSML-T2 28/2024',
    'SSML-T2 29/2024',
    'SSML-T2 3/2025',
    'SSML-T2 30/2024',
    'SSML-T2 31/2024',
    'SSML-T2 32/2024',
    'SSML-T2 33/2024',
    'SSML-T2 34/2024',
    'SSML-T2 35/2024',
    'SSML-T2 36/2024',
    'SSML-T2 37/2024',
    'SSML-T2 38/2024',
    'SSML-T2 39/2024',
    'SSML-T2 4/2024',
    'SSML-T2 4/2025',
    'SSML-T2 40/2024',
    'SSML-T2 41/2024',
    'SSML-T2 42/2024',
    'SSML-T2 43/2024',
    'SSML-T2 44/2024',
    'SSML-T2 45/2024',
    'SSML-T2 46/2024',
    'SSML-T2 48/2024',
    'SSML-T2 49/2024',
    'SSML-T2 5/2025',
    'SSML-T2 50/2024',
    'SSML-T2 51/2024',
    'SSML-T2 52/2024',
    'SSML-T2 53/2024',
    'SSML-T2 54/2024',
    'SSML-T2 55/2024',
    'SSML-T2 56/2024',
    'SSML-T2 57/2024',
    'SSML-T2 58/2024',
    'SSML-T2 59/2024',
    'SSML-T2 6/2024',
    'SSML-T2 6/2025',
    'SSML-T2 60/2024',
    'SSML-T2 61/2024',
    'SSML-T2 62/2024',
    'SSML-T2 63/2024',
    'SSML-T2 64/2024',
    'SSML-T2 65/2024',
    'SSML-T2 7/2025',
    'SSML-T2 8/2025',
    'SSML-T2 9/2024',
    'SSML-T2 9/2025',
]

# ---------------------------------------------------------------- code list
def load_codes():
    """Built-in list + bulk GeoJSON (if found) + discovered_codes.txt + extra_codes.txt."""
    codes = set(KNOWN_CODES)
    for bulk in (BULK, "data/raw/active_licences.geojson"):
        if Path(bulk).exists():
            d = json.load(open(bulk, encoding="utf-8"))
            codes |= {f["properties"]["code"] for f in d["features"]
                      if f["properties"]["code"].startswith("SSML-T")}
            break
    for extra in (DISCOVERED, EXTRA):
        if Path(extra).exists():
            codes |= {l.strip() for l in open(extra, encoding="utf-8") if l.strip()}
    return sorted(codes)


# ---------------------------------------------------------------- parsing
CANON = {"license code": "License Code", "type": "Type", "status": "Status",
         "register": "Register", "owner": "Owner",
         "area (hectares)": "Area (hectares)", "start date": "Start Date",
         "application date": "Application Date", "expiry date": "Expiry Date",
         "province": "Province", "district": "District"}


def _clean(text):
    return text.replace("\xa0", " ").replace("\r", "")


def _find(lines, label):
    for i, l in enumerate(lines):
        if l.strip().lower() == label:
            return i
    return -1


def parse_general(text):
    """Read 'Label<TAB>Value' rows (what the live page gives) or 'Label' / 'Value'
    on separate lines. Case-insensitive."""
    lines = [l.strip() for l in _clean(text).splitlines() if l.strip()]
    rec = {}
    for i, l in enumerate(lines):
        if "\t" in l:
            # a row can hold several label/value pairs: Label, Value, LABEL, Value
            cells = [c.strip() for c in l.split("\t")]
            k = 0
            while k < len(cells):
                key = CANON.get(cells[k].lower())
                if key:
                    val = ""
                    if k + 1 < len(cells) and cells[k + 1].lower() not in CANON:
                        val = cells[k + 1]
                        k += 1
                    rec.setdefault(key, val)
                k += 1
        else:
            key = CANON.get(l.lower())
            if key and key not in rec and i + 1 < len(lines):
                rec[key] = lines[i + 1]
    pub = next((l for l in lines if l.lower().startswith("published")), "")
    rec["Published"] = re.sub(r"(?i)^published", "", pub).strip()
    return rec if "License Code" in rec else {}


DMS = re.compile(r"([NSEW])\s*(\d+)\s*°\s*(\d+)\s*'\s*(\d+(?:\.\d+)?)\s*\"?")

def dms_to_dd(s):
    m = DMS.search(s)
    if not m:
        return None
    h, d, mi, se = m.group(1), int(m.group(2)), int(m.group(3)), float(m.group(4))
    dd = d + mi / 60 + se / 3600
    return -dd if h in "SW" else dd


def parse_beacons(text):
    """Rows look like 'A1<TAB>N5° 0' 33"<TAB>W1° 57' 39"' (header: BEACON LATITUDE LONGITUDE)."""
    lines = [l.strip() for l in _clean(text).splitlines() if l.strip()]
    gi = _find(lines, "gis beacons")
    if gi < 0:
        return []
    block = []
    for l in lines[gi + 1:]:
        if l.lower().startswith("published"):
            break
        block.append(l)
    rows = []
    if any("\t" in l for l in block):
        for l in block:
            cells = [c.strip() for c in l.split("\t") if c.strip()]
            if len(cells) >= 3 and cells[0].lower() != "beacon":
                rows.append(cells[:3])
    else:  # one value per line
        block = [l for l in block if l.lower() not in ("beacon", "latitude", "longitude")]
        rows = [block[k:k + 3] for k in range(0, len(block) - 2, 3)]
    out = []
    for name, lat, lon in rows:
        out.append({"beacon": name, "lat_dms": lat, "lon_dms": lon,
                    "lat": dms_to_dd(lat), "lon": dms_to_dd(lon)})
    return out


# ---------------------------------------------------------------- scraping
def _has(page, phrase):
    return page.evaluate(
        "p => document.body.innerText.toLowerCase().includes(p)", phrase.lower())


def _dump_debug(page, code):
    d = Path("data/debug"); d.mkdir(parents=True, exist_ok=True)
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", code)
    try:
        page.screenshot(path=str(d / f"{stem}.png"), full_page=True)
        (d / f"{stem}.txt").write_text(page.inner_text("body"), "utf-8")
        (d / f"{stem}.html").write_text(page.content(), "utf-8")
        print(f"   debug files saved in {d}")
    except Exception:
        pass


def scrape_one(page, code):
    page.goto(BASE + quote(code, safe=""), wait_until="domcontentloaded", timeout=60000)
    try:
        page.wait_for_function(
            "document.body.innerText.toLowerCase().includes('license code')",
            timeout=WAIT_MS)
    except Exception:
        _dump_debug(page, code)
        raise RuntimeError("licence details never appeared (see data/debug)")
    page.wait_for_timeout(800)
    general = page.inner_text("body")

    beacons_text = ""
    # the nav bar also has a 'MAP' link, so try every 'Map' match, last (the tab) first
    cands = page.get_by_text(re.compile(r"^\s*map\s*$", re.I))
    n = cands.count()
    for k in reversed(range(n)):
        try:
            cands.nth(k).click(timeout=3000)
            page.wait_for_function(
                "document.body.innerText.toLowerCase().includes('gis beacons')",
                timeout=6000)
            page.wait_for_timeout(500)
            beacons_text = page.inner_text("body")
            break
        except Exception:
            continue
    if not beacons_text:
        print(f"   ! no beacons found for {code}")
        _dump_debug(page, code)
    return {"code": code, "general_text": general, "map_text": beacons_text}


def run_scrape(codes):
    from playwright.sync_api import sync_playwright
    RAW.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        page = browser.new_page()
        for i, code in enumerate(codes, 1):
            f = RAW / (re.sub(r"[^A-Za-z0-9._-]+", "_", code) + ".json")
            if f.exists():
                print(f"[{i}/{len(codes)}] skip {code}")
                continue
            try:
                rec = scrape_one(page, code)
                f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), "utf-8")
                g, b = parse_general(rec["general_text"]), parse_beacons(rec["map_text"])
                print(f"[{i}/{len(codes)}] {code}: {g.get('Owner','?')} | {len(b)} beacons")
            except Exception as e:
                print(f"[{i}/{len(codes)}] FAILED {code}: {e}")
            time.sleep(DELAY)
        browser.close()


# ---------------------------------------------------------------- build
def run_build():
    import pandas as pd, geopandas as gpd
    from shapely.geometry import Polygon
    lic_rows, bea_rows, geoms = [], [], []
    for f in sorted(RAW.glob("*.json")):
        rec = json.loads(f.read_text("utf-8"))
        g = parse_general(rec["general_text"])
        g["code"] = rec["code"]
        b = parse_beacons(rec["map_text"])
        for x in b:
            bea_rows.append({"code": rec["code"], **x})
        poly_area = None
        pts = [(x["lon"], x["lat"]) for x in b if x["lat"] is not None]
        if len(pts) >= 3:
            poly = Polygon(pts)
            if not poly.is_valid:
                poly = poly.buffer(0)
            geoms.append((rec["code"], poly))
            poly_area = gpd.GeoSeries([poly], crs=4326).to_crs(32630).area.iloc[0] / 1e4
        g["n_beacons"] = len(b)
        g["beacon_area_ha"] = round(poly_area, 2) if poly_area else None
        lic_rows.append(g)

    OUT.mkdir(parents=True, exist_ok=True)
    lic = pd.DataFrame(lic_rows)
    lic = lic.rename(columns={"License Code": "license_code", "Type": "type",
        "Status": "status", "Register": "register", "Owner": "owner",
        "Area (hectares)": "area_ha_listed", "Start Date": "start_date",
        "Application Date": "application_date", "Expiry Date": "expiry_date",
        "Province": "province", "District": "district", "Published": "published"})
    for c in ["start_date", "application_date", "expiry_date"]:
        if c in lic:
            lic[c] = pd.to_datetime(lic[c], format="%d-%m-%Y", errors="coerce")
    lic.to_csv(OUT / "ssml_tarkwa_licences.csv", index=False)
    pd.DataFrame(bea_rows).to_csv(OUT / "ssml_tarkwa_beacons.csv", index=False)
    if geoms:
        gdf = gpd.GeoDataFrame(
            lic.merge(pd.DataFrame(geoms, columns=["code", "geometry"]), on="code"),
            geometry="geometry", crs=4326)
        gdf.to_file(OUT / "ssml_tarkwa_polygons.geojson", driver="GeoJSON")
    print(f"licences: {len(lic)} | beacons: {len(bea_rows)} | polygons: {len(geoms)}")


# ---------------------------------------------------------------- discover
def run_discover():
    """Walk the site's Licenses list page and collect every licence code that belongs to
    the Tarkwa small-scale register (code starts with SSML-T, or the row says 'Tarkwa District')."""
    import csv
    from urllib.parse import unquote
    from playwright.sync_api import sync_playwright
    d = Path("data/debug"); d.mkdir(parents=True, exist_ok=True)
    found = {}                      # code -> row text
    with sync_playwright() as p:
        br = p.chromium.launch(headless=HEADLESS)
        page = br.new_page()
        jsons = []
        def on_resp(r):
            try:
                if "json" in r.headers.get("content-type", "") and "collect" not in r.url:
                    jsons.append({"url": r.url, "body": r.json()})
            except Exception:
                pass
        page.on("response", on_resp)
        page.goto("https://ghana.revenuedev.org/license", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(6000)

        # narrow the list with the search box if there is one
        try:
            box = page.locator("input[type=search], input[placeholder*=earch], input[type=text]").first
            box.fill("SSML-T", timeout=3000)
            page.keyboard.press("Enter")
            page.wait_for_timeout(2500)
        except Exception:
            print("  (no search box found, reading the full list)")

        for pg in range(1, 80):
            rows = page.eval_on_selector_all(
                "a[href*='/license/']",
                "els => els.map(e => [e.getAttribute('href'), (e.closest('tr')||e.parentElement).innerText])")
            new = 0
            for href, txt in rows:
                code = unquote(href.split("/license/")[-1]).strip()
                if not code or code in found:
                    continue
                txt = " ".join(txt.split())
                if code.startswith("SSML-T") or "tarkwa district" in txt.lower():
                    found[code] = txt; new += 1
            print(f"page {pg}: {len(rows)} links, {new} new Tarkwa small-scale codes (total {len(found)})")
            nxt = page.get_by_role("button", name=re.compile(r"next|›|»|>", re.I))
            if nxt.count() == 0:
                nxt = page.get_by_role("link", name=re.compile(r"next|›|»|>", re.I))
            try:
                if nxt.count() == 0 or not nxt.last.is_enabled():
                    break
                nxt.last.click(timeout=3000)
                page.wait_for_timeout(1500)
            except Exception:
                break

        page.screenshot(path=str(d / "license_list.png"), full_page=True)
        (d / "license_list.txt").write_text(page.inner_text("body"), "utf-8")
        (d / "license_list_json.json").write_text(json.dumps(jsons, ensure_ascii=False)[:5_000_000], "utf-8")
        br.close()

    Path(DISCOVERED).write_text("\n".join(sorted(found)), "utf-8")
    with open(d / "discover_rows.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["code", "row_text"])
        for c in sorted(found): w.writerow([c, found[c]])
    print(f"\nfound {len(found)} codes (expected {EXPECTED}) -> {DISCOVERED}")
    if len(found) != EXPECTED:
        print("count differs from EXPECTED: see data/debug/license_list.png and license_list.txt")


# ---------------------------------------------------------------- QA
def run_check():
    """Validate the dataset: completeness, beacons, areas, and agreement with the bulk file."""
    import pandas as pd, geopandas as gpd
    lic = pd.read_csv(OUT / "ssml_tarkwa_licences.csv")
    bea = pd.read_csv(OUT / "ssml_tarkwa_beacons.csv")
    poly = gpd.read_file(OUT / "ssml_tarkwa_polygons.geojson")
    expected = load_codes()
    got = set(lic["license_code"].dropna())
    print("=== 1. Completeness ===")
    print(f"expected {len(expected)} codes, scraped {len(got)} (target {EXPECTED})")
    if len(got) != EXPECTED: print(f"!! {EXPECTED - len(got)} short of {EXPECTED}")
    missing = sorted(set(expected) - got)
    print("not scraped:", missing or "none")
    print("duplicates:", lic["license_code"].duplicated().sum())

    print("\n=== 2. Field checks ===")
    for c in ["owner", "status", "register", "expiry_date", "district"]:
        if c in lic: print(f"empty {c}: {lic[c].isna().sum()}")
    print("register values:", lic["register"].value_counts().to_dict() if "register" in lic else "n/a")
    print("status values:", lic["status"].value_counts().to_dict())
    exp = pd.to_datetime(lic["expiry_date"], errors="coerce")
    print("expired (expiry < today):", int((exp < pd.Timestamp.today()).sum()))

    print("\n=== 3. Beacons ===")
    print("licences with no beacons:", lic.loc[lic["n_beacons"] == 0, "license_code"].tolist() or "none")
    print("licences with < 3 beacons:", lic.loc[lic["n_beacons"].between(1, 2), "license_code"].tolist() or "none")
    print("beacons that failed to parse:", int(bea[["lat", "lon"]].isna().any(axis=1).sum()))
    out = bea[(bea.lat < 4.5) | (bea.lat > 6.5) | (bea.lon < -3.2) | (bea.lon > -1.0)]
    print("beacons outside the expected Western Region box:", len(out))
    if len(out): print(out[["code", "beacon", "lat", "lon"]].to_string(index=False))

    print("\n=== 4. Area: listed vs calculated from beacons ===")
    lic["area_ha_listed"] = pd.to_numeric(lic["area_ha_listed"], errors="coerce")
    lic["area_diff_pct"] = ((lic["beacon_area_ha"] - lic["area_ha_listed"]).abs()
                            / lic["area_ha_listed"] * 100).round(1)
    bad = lic[lic["area_diff_pct"] > 25]
    print("licences where areas differ by more than 25%:", len(bad))
    if len(bad):
        print(bad[["license_code", "area_ha_listed", "beacon_area_ha", "area_diff_pct"]].to_string(index=False))

    print("\n=== 5. Agreement with the bulk GeoJSON ===")
    if Path(BULK).exists():
        bulk = gpd.read_file(BULK).set_crs(4326, allow_override=True)
        m = poly.merge(bulk[["code", "holder", "geometry"]].rename(columns={"geometry": "bulk_geom"}),
                       left_on="license_code", right_on="code", suffixes=("", "_bulk"))
        rows = []
        for _, r in m.iterrows():
            a, b = r.geometry, r.bulk_geom
            iou = a.intersection(b).area / a.union(b).area if a.union(b).area else 0
            rows.append((r.license_code, round(iou, 3),
                         str(r.get("owner", "")).strip().lower() == str(r.holder).strip().lower()))
        q = pd.DataFrame(rows, columns=["code", "overlap_iou", "owner_matches"])
        print("compared:", len(q))
        print("boundaries matching (IoU > 0.95):", int((q.overlap_iou > 0.95).sum()))
        print("boundary mismatches:", q[q.overlap_iou <= 0.95].to_string(index=False) if (q.overlap_iou <= 0.95).any() else "none")
        print("owner name differs from bulk file:", q[~q.owner_matches].code.tolist() or "none")
    else:
        print(f"{BULK} not found, skipped")

    print("\n=== 6. Overlaps between small-scale licences ===")
    p = poly.to_crs(32630)
    pairs = []
    for i in range(len(p)):
        for j in range(i + 1, len(p)):
            ar = p.geometry.iloc[i].intersection(p.geometry.iloc[j]).area / 1e4
            if ar > 0.05: pairs.append((p.license_code.iloc[i], p.license_code.iloc[j], round(ar, 2)))
    print("overlapping pairs (>0.05 ha):", len(pairs))
    for x in pairs[:15]: print("  ", x)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "scrape"
    if cmd == "test":
        from playwright.sync_api import sync_playwright
        code = sys.argv[2] if len(sys.argv) > 2 else "SSML-T2 17/2025"
        with sync_playwright() as p:
            br = p.chromium.launch(headless=HEADLESS); pg = br.new_page()
            rec = scrape_one(pg, code); br.close()
        print(json.dumps(parse_general(rec["general_text"]), indent=1))
        print(json.dumps(parse_beacons(rec["map_text"]), indent=1))
    elif cmd == "scrape":
        codes = load_codes(); print(len(codes), "codes"); run_scrape(codes)
    elif cmd == "build":
        run_build()
    elif cmd == "discover":
        run_discover()
    elif cmd == "check":
        run_check()