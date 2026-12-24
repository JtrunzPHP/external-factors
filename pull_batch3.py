"""Batch 3: every outside data set still needed for the return drivers study, in one run.
Parts: (1) the time of day of every insider Form 4 filing, (2) shares outstanding through time, (3) every line of every earnings release that mentions an operating measure,
(4) federal disaster declarations by county, (5) weekly hospital admissions for flu, COVID and RSV, (6) weekly drug acquisition costs, (7) Medicaid managed care enrollment by plan.
Each part writes its own files and a line in out/run_log.txt, and a failure in one part does not stop the others."""
import os, re, io, csv, json, time, html, gzip, hashlib, datetime, traceback
import requests
import pandas as pd

TICKERS = ['A', 'ABCL', 'ABSI', 'ABT', 'ACHC', 'ADPT', 'ADUS', 'AGL', 'AHCO', 'AHR', 'ALGN', 'ALHC', 'AMN', 'AMWL', 'AON', 'ARDT', 'ARE', 'ASTH', 'ATR', 'AVAH', 'AVTR', 'AZTA', 'BAX', 'BDX', 'BIO', 'BKD', 'BNGO', 'BRKR', 'BTSG', 'CAH', 'CCSI', 'CDXS', 'CERT', 'CHE', 'CHWY', 'CI', 'CLOV', 'CLVT', 'CNC', 'CON', 'COR', 'CRL', 'CRVL', 'CSBR', 'CTEV', 'CTKB', 'CTRE', 'CVS', 'CYH', 'CYRX', 'DCGO', 'DGX', 'DH', 'DHR', 'DOC', 'DOCS', 'DVA', 'DXCM', 'DYAI', 'EHC', 'EHTH', 'ELAN', 'ELV', 'ENSG', 'ENTG', 'EVH', 'FMS', 'FTRE', 'GDRX', 'GRAL', 'GRDN', 'HBIO', 'HCA', 'HCAT', 'HCSG', 'HIMS', 'HQY', 'HR', 'HSIC', 'HSTM', 'HUM', 'ICLR', 'IDXX', 'ILMN', 'INNV', 'IQV', 'JNJ', 'JYNT', 'LFCR', 'LFMD', 'LFST', 'LH', 'MASS', 'MCK', 'MD', 'MDRX', 'MDT', 'MEDP', 'MLAB', 'MMS', 'MOH', 'MPT', 'MRVI', 'MTD', 'NAUT', 'NEO', 'NHC', 'NHI', 'NUTX', 'NVST', 'ODD', 'OHI', 'OMCL', 'OPCH', 'OPRX', 'OSCR', 'PACB', 'PACS', 'PAHC', 'PETS', 'PGNY', 'PHR', 'PNTG', 'PRVA', 'RDNT', 'RGEN', 'RVTY', 'SBRA', 'SCI', 'SCND', 'SEER', 'SGRY', 'SLQT', 'SNDA', 'STLN', 'STVN', 'TDOC', 'THC', 'TKNO', 'TMO', 'TRUP', 'TXG', 'UHS', 'UNH', 'USPH', 'VEEV', 'VTR', 'WAT', 'WAY', 'WCN', 'WELL', 'WOOF', 'WST', 'XRAY', 'ZTS']
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Parkman Healthcare Partners research jtrunz@parkmanhp.com"), "Accept-Encoding": "gzip, deflate"}
OUT = "out"; os.makedirs(OUT, exist_ok=True); NREL = 6
for k in range(1, NREL + 1): os.makedirs("out_rel_%d" % k, exist_ok=True)
T0 = time.time(); LOGF = open(os.path.join(OUT, "run_log.txt"), "w")
def log(*a):
    s = "[%6.0fs] " % (time.time() - T0) + " ".join(str(x) for x in a); print(s, flush=True); LOGF.write(s + "\n"); LOGF.flush()
def get(url, headers=None, params=None, tries=4, pause=0.13, timeout=60, stream=False):
    last = None
    for k in range(tries):
        try:
            r = requests.get(url, headers=headers or UA, params=params, timeout=timeout, stream=stream)
            if r.status_code == 200: time.sleep(pause); return r
            last = "status %s" % r.status_code
            if r.status_code in (403, 429): time.sleep(8 + 6 * k)
            elif r.status_code == 404: return None
        except Exception as e: last = repr(e)[:120]
        time.sleep(1.5 * (k + 1))
    log("  gave up on", url[:110], last); return None
def part(name):
    def deco(fn):
        log("START", name)
        try: fn(); log("DONE ", name)
        except Exception as e: log("FAILED", name, repr(e)[:300]); log(traceback.format_exc()[-900:])
    return deco

# ---------------------------------------------------------------- SEC: company list and filing lists
CIK = {}; SUBS = {}
@part("SEC company list")
def _():
    r = get("https://www.sec.gov/files/company_tickers.json"); m = {v["ticker"].upper(): int(v["cik_str"]) for v in r.json().values()}
    for t in TICKERS:
        for cand in (t, t.replace(".", "-"), t.replace("/", "-")):
            if cand.upper() in m: CIK[t] = m[cand.upper()]; break
    log("  tickers", len(TICKERS), "matched to a CIK", len(CIK), "| not matched:", ",".join(sorted(set(TICKERS) - set(CIK)))[:300])
def filings_for(cik):
    """Every filing for a company from the SEC submissions files: form, filing date, accepted time, accession, primary document, items."""
    rows = []; r = get("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if r is None: return rows
    j = r.json(); blocks = [j.get("filings", {}).get("recent", {})]
    for f in j.get("filings", {}).get("files", []):
        rr = get("https://data.sec.gov/submissions/" + f["name"])
        if rr is not None: blocks.append(rr.json())
    for b in blocks:
        n = len(b.get("accessionNumber", []))
        for i in range(n): rows.append(dict(form=b["form"][i], filing_date=b["filingDate"][i], accepted=b.get("acceptanceDateTime", [""] * n)[i], accession=b["accessionNumber"][i], primary=b.get("primaryDocument", [""] * n)[i], items=b.get("items", [""] * n)[i]))
    return rows
@part("1 and 3a: filing lists (insider filing times, list of earnings releases)")
def _():
    f4 = []; rel = []
    for t, cik in sorted(CIK.items()):
        rows = filings_for(cik); SUBS[t] = rows
        for x in rows:
            if x["filing_date"] < "2014-06-01": continue
            if x["form"] in ("4", "4/A"): f4.append(dict(ticker=t, cik=cik, form=x["form"], filing_date=x["filing_date"], accepted=x["accepted"], accession=x["accession"]))
            if x["form"] in ("8-K", "8-K/A") and "2.02" in (x["items"] or ""): rel.append(dict(ticker=t, cik=cik, filing_date=x["filing_date"], accepted=x["accepted"], accession=x["accession"], primary=x["primary"]))
    pd.DataFrame(f4).to_csv(os.path.join(OUT, "form4_times.csv"), index=False); pd.DataFrame(rel).to_csv(os.path.join(OUT, "earnings_release_list.csv"), index=False); log("  Form 4 filings", len(f4), "| earnings releases", len(rel), "| names", len(SUBS))

# ---------------------------------------------------------------- SEC: shares outstanding through time
@part("2: shares outstanding")
def _():
    rows = []
    for t, cik in sorted(CIK.items()):
        r = get("https://data.sec.gov/api/xbrl/companyfacts/CIK%010d.json" % cik)
        if r is None: continue
        facts = r.json().get("facts", {})
        for ns, tag in (("dei", "EntityCommonStockSharesOutstanding"), ("us-gaap", "CommonStockSharesOutstanding"), ("us-gaap", "WeightedAverageNumberOfDilutedSharesOutstanding")):
            for unit, arr in facts.get(ns, {}).get(tag, {}).get("units", {}).items():
                for a in arr: rows.append(dict(ticker=t, tag=tag, end=a.get("end"), value=a.get("val"), filed=a.get("filed"), form=a.get("form"), fy=a.get("fy"), fp=a.get("fp")))
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "shares_outstanding.csv"), index=False); log("  share count rows", len(rows))

# ---------------------------------------------------------------- SEC: every release line that mentions an operating measure
KW = ["booking", "backlog", "book-to-bill", "book to bill", "retention", "remaining performance", "rpo", "annual recurring", "annualized recurring", " arr ", "recurring revenue", "subscription", "customers", "clients", "subscribers", "members", "membership", "enrollment", "lives", "users", "visits", "admissions", "patient days", "census", "occupancy", "length of stay", "treatments", "procedures", "cases", "surgeries", "surgical", "prescriptions", "scripts", "same-store", "same store", "same-facility", "same facility", "same-center", "same center", "same-practice", "same-clinic", "comparable", "organic", "volume", "volumes", "revenue per", "per member", "pmpm", "rate per", "yield", "take rate", "churn", "utilization", "headcount", "employees", "clinicians", "providers", "physicians", "centers", "clinics", "locations", "facilities", "de novo", "units", "shipments", "installed base", "placements", "tests", "requisitions", "accessions", "studies", "scans", "medical loss ratio", "medical care ratio", "benefit ratio", "medical cost ratio", "mlr", "mcr", "days in claims payable", "net new", "awards", "pipeline", "wins", "cancellation", "bill rate", "fill rate", "travelers", "hours", "average daily", "adc", "episodes", "discharges", "starts of care", "ffo", "noi", "leased", "coverage", "guidance", "outlook", "expects", "raises", "lowers", "reaffirm"]
NUM = re.compile(r"\d")
def html_lines(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h); h = re.sub(r"(?i)</t[dh]>", " | ", h); h = re.sub(r"(?i)</tr>|<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", h); h = re.sub(r"(?s)<[^>]+>", " ", h); h = html.unescape(h).replace("\xa0", " ")
    out = []
    for x in h.split("\n"):
        x = re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"\s+", " ", x)).strip(" |")
        if 20 <= len(x) <= 600 and NUM.search(x):
            lx = " " + x.lower() + " "
            if any(k in lx for k in KW): out.append(x)
    seen = set(); res = []
    for x in out:
        if x not in seen: seen.add(x); res.append(x)
    return res[:500]
@part("3b: earnings release lines")
def _():
    lst = pd.read_csv(os.path.join(OUT, "earnings_release_list.csv"), dtype=str); lst = lst[lst.filing_date >= "2015-01-01"]; writers = {}; n_doc = n_line = 0
    def wr(t):
        k = int(hashlib.md5(t.encode()).hexdigest(), 16) % NREL + 1
        if k not in writers:
            f = gzip.open("out_rel_%d/release_lines_part%d.csv.gz" % (k, k), "wt", newline="", encoding="utf-8"); w = csv.writer(f); w.writerow(["ticker", "filing_date", "accepted", "accession", "document", "line_no", "line"]); writers[k] = (f, w)
        return writers[k][1]
    for i, x in enumerate(lst.itertuples()):
        if time.time() - T0 > 5.0 * 3600: log("  stopped for time at release", i, "of", len(lst)); break
        acc = x.accession.replace("-", ""); base = "https://www.sec.gov/Archives/edgar/data/%s/%s/" % (int(x.cik), acc); r = get(base + "index.json")
        if r is None: continue
        try: items = r.json()["directory"]["item"]
        except Exception: continue
        docs = [d for d in items if d.get("name", "").lower().endswith((".htm", ".html")) and not re.match(r"(?i)^r\d+\.htm", d["name"]) and "index" not in d["name"].lower()]
        prim = (x.primary or "").lower(); cand = [d for d in docs if d["name"].lower() != prim and re.search(r"(?i)ex[-_]?99|exhibit99|press|earn|release|991", d["name"])]
        if not cand:
            rest = [d for d in docs if d["name"].lower() != prim]; rest.sort(key=lambda d: -int(str(d.get("size") or "0").replace(",", "") or 0) if str(d.get("size") or "").replace(",", "").isdigit() else 0); cand = rest[:1]
        for d in cand[:2]:
            rr = get(base + d["name"])
            if rr is None: continue
            lines = html_lines(rr.text); w = wr(x.ticker); n_doc += 1; n_line += len(lines)
            for k, ln in enumerate(lines): w.writerow([x.ticker, x.filing_date, x.accepted, x.accession, d["name"], k, ln])
        if i % 250 == 0: log("  releases done", i, "of", len(lst), "| documents", n_doc, "| lines", n_line)
    for f, w in writers.values(): f.close()
    log("  documents read", n_doc, "| lines kept", n_line)

# ---------------------------------------------------------------- FEMA disaster declarations by county
@part("4: FEMA disaster declarations")
def _():
    rows = []; skip = 0
    while skip < 400000:
        r = get("https://www.fema.gov/api/open/v2/DisasterDeclarationsSummaries", headers={"User-Agent": "research"}, params={"$filter": "declarationDate ge '2014-01-01T00:00:00.000z'", "$top": 1000, "$skip": skip, "$format": "json"}, pause=0.3)
        if r is None: break
        b = r.json().get("DisasterDeclarationsSummaries", [])
        if not b: break
        rows += [{k: x.get(k) for k in ("disasterNumber", "state", "declarationType", "declarationDate", "incidentType", "declarationTitle", "incidentBeginDate", "incidentEndDate", "fipsStateCode", "fipsCountyCode", "designatedArea")} for x in b]; skip += 1000
    pd.DataFrame(rows).to_csv(os.path.join(OUT, "fema_disaster_declarations.csv"), index=False); log("  declarations by county", len(rows))

# ---------------------------------------------------------------- CDC: weekly hospital admissions for flu, COVID and RSV
def socrata_find(domain, q, must):
    r = get("https://api.us.socrata.com/api/catalog/v1", headers={"User-Agent": "research"}, params={"domains": domain, "search_context": domain, "q": q, "limit": 40}, pause=0.3)
    if r is None: return []
    return [(x["resource"]["id"], x["resource"]["name"]) for x in r.json().get("results", []) if all(m.lower() in x["resource"]["name"].lower() for m in must)]
@part("5: CDC respiratory hospital admissions")
def _():
    want = [("Weekly Hospital Respiratory Data", ["weekly", "hospital", "respiratory", "jurisdiction"], "cdc_hospital_respiratory_weekly.csv"), ("RESP-NET hospitalizations RSV COVID-19 flu rates", ["rsv", "covid", "flu", "hospitalization"], "cdc_respnet_rates.csv")]
    for q, must, fn in want:
        hits = socrata_find("data.cdc.gov", q, must); log("  search", q, "->", hits[:3])
        for rid, name in hits[:1]:
            r = get("https://data.cdc.gov/resource/%s.csv" % rid, headers={"User-Agent": "research"}, params={"$limit": 2000000}, timeout=300, pause=0.3)
            if r is not None: open(os.path.join(OUT, fn), "w", encoding="utf-8").write(r.text); log("  saved", fn, len(r.text) // 1000, "KB from", rid, name)

# ---------------------------------------------------------------- Medicaid.gov: weekly drug acquisition costs and managed care enrollment
def medicaid_catalog():
    r = get("https://data.medicaid.gov/api/1/metastore/schemas/dataset/items", headers={"User-Agent": "research"}, params={"show-reference-ids": "false"}, timeout=180, pause=0.3); out = []
    if r is None: return out
    for it in r.json():
        for d in it.get("distribution", []) or []:
            u = d.get("downloadURL") or (d.get("data", {}) or {}).get("downloadURL")
            if u: out.append((it.get("title", ""), u)); break
    return out
CAT = []
@part("6: weekly drug acquisition costs (NADAC)")
def _():
    global CAT
    CAT = medicaid_catalog(); log("  Medicaid.gov data sets listed", len(CAT)); sets = [(t, u) for t, u in CAT if "nadac" in t.lower() and "comparison" not in t.lower()]; log("  NADAC files", len(sets), [t[:50] for t, u in sets][:14]); frames = []
    for t, u in sets:
        try:
            for ch in pd.read_csv(u, dtype=str, chunksize=400000, low_memory=False):
                ch.columns = [re.sub(r"[^a-z0-9]+", "_", c.lower()).strip("_") for c in ch.columns]; c = {k: next((x for x in ch.columns if x in v), None) for k, v in dict(ndc=("ndc",), price=("nadac_per_unit",), date=("as_of_date", "effective_date"), cls=("classification_for_rate_setting",), otc=("otc",)).items()}
                if not (c["ndc"] and c["price"] and c["date"]): log("  columns not recognised in", t[:40], list(ch.columns)[:12]); break
                d = pd.DataFrame({"ndc": ch[c["ndc"]], "price": pd.to_numeric(ch[c["price"]], errors="coerce"), "date": pd.to_datetime(ch[c["date"]], errors="coerce"), "cls": ch[c["cls"]].str[:1] if c["cls"] else "?", "otc": ch[c["otc"]] if c["otc"] else "?"}).dropna(subset=["price", "date"]); frames.append(d)
        except Exception as e: log("  could not read", t[:50], repr(e)[:120])
    if not frames: return
    a = pd.concat(frames, ignore_index=True).drop_duplicates(["ndc", "date"]).sort_values(["ndc", "date"]); a["chg"] = a.groupby("ndc").price.pct_change(); a["gap"] = a.groupby("ndc").date.diff().dt.days; a = a[(a.gap <= 21) & a.chg.notna()]
    g = a.groupby(["date", "cls"]).chg.agg(n="size", mean_change="mean", median_change="median", share_up=lambda x: (x > 0).mean(), share_down=lambda x: (x < 0).mean()).reset_index(); g.to_csv(os.path.join(OUT, "nadac_weekly_price_changes.csv"), index=False); log("  weekly rows", len(g), "| drug-weeks", len(a))
@part("7: Medicaid managed care enrollment by plan")
def _():
    sets = [(t, u) for t, u in (CAT or medicaid_catalog()) if "managed care enrollment" in t.lower()]; log("  files", len(sets)); k = 0
    for t, u in sets[:40]:
        r = get(u, headers={"User-Agent": "research"}, timeout=180, pause=0.3)
        if r is not None and len(r.content) < 60e6: open(os.path.join(OUT, "medicaid_mc_enrollment_%02d_%s.csv" % (k, re.sub(r"[^a-z0-9]+", "_", t.lower())[:60])), "wb").write(r.content); k += 1
    log("  files saved", k)
log("ALL PARTS FINISHED"); LOGF.close()
