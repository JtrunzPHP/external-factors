#!/usr/bin/env python3
"""
External factors pull for the healthcare services return drivers study. Version 3.

Public data only, no keys, no extra packages. In this order:
  1. Federal Register: every CMS proposed and final rule, with publication dates
  2. Coverage: Medicaid and CHIP enrollment, Medicare and MA enrollment, exchange effectuated enrollment
  3. CDC national influenza-like illness by week, and the dates on the CMS fact sheets for the MA rate notices
  4. FRED series (rates, credit, labor, health care labor by setting, prices, spending, policy uncertainty)
  5. Rule text: for each annual Medicare payment rule since 2015, the summary and the sentences
     that state the payment update, pulled from the Federal Register text of the rule itself

New in version 3: blocks 2 and 5, more FRED series, and a fix for the two wage series that failed.
Every block is independent. A failure in one never stops the others, and files are written as the run goes.

Outputs (folder "output"):
  federal_register_cms_rules.csv, medicaid_chip_enrollment.csv, medicare_enrollment.csv,
  exchange_effectuated_enrollment.csv, cdc_ili_national_weekly.csv, fred_series_long.csv,
  fred_series_status.csv, cms_fact_sheet_dates.csv, rule_text_extracts.csv, rule_text_status.csv, run_log.txt
"""
import csv, json, os, re, sys, time, html, datetime, urllib.request, urllib.parse, urllib.error

START_YEAR = 2015
OUT = "output"
TIMEOUT = 25
FRED_BUDGET = 15 * 60
RULE_TEXT_BUDGET = 40 * 60
MAX_BYTES = 30 * 1024 * 1024
T0 = time.time()

UA_DEFAULT_FIRST = [None, {"User-Agent": "curl/8.5.0"}]
UA_NAMED_FIRST = [{"User-Agent": "external-factors-research-pull/3.0"}, None, {"User-Agent": "curl/8.5.0"}]

FRED_SERIES = [
    # id, description, group, standing ("standard" came back before or is a core series, "trial" is a best guess at the identifier)
    ("DGS10", "10-year Treasury yield", "Rates", "standard"),
    ("DGS2", "2-year Treasury yield", "Rates", "standard"),
    ("DFF", "Effective federal funds rate", "Rates", "standard"),
    ("T10Y2Y", "10-year minus 2-year Treasury spread", "Rates", "standard"),
    ("BAMLH0A0HYM2", "US high yield option-adjusted spread", "Credit", "standard"),
    ("BAMLC0A0CM", "US investment grade corporate option-adjusted spread", "Credit", "standard"),
    ("VIXCLS", "VIX", "Market", "standard"),
    ("DTWEXBGS", "Broad trade-weighted US dollar index", "Market", "standard"),
    ("UNRATE", "Unemployment rate", "Labor", "standard"),
    ("PAYEMS", "Total nonfarm payrolls", "Labor", "standard"),
    ("ICSA", "Initial jobless claims", "Labor", "standard"),
    ("CES0500000003", "Average hourly earnings, total private", "Labor", "standard"),
    ("ECIWAG", "Employment cost index, wages and salaries, private industry", "Labor", "standard"),
    ("JTSJOL", "Job openings, total nonfarm", "Labor", "standard"),
    ("CES6562000001", "Employment, health care", "Health care labor", "standard"),
    ("CES6562100001", "Employment, ambulatory health care services", "Health care labor", "standard"),
    ("CES6562200001", "Employment, hospitals", "Health care labor", "standard"),
    ("CES6562300001", "Employment, nursing and residential care facilities", "Health care labor", "standard"),
    ("CES6562160001", "Employment, home health care services", "Health care labor", "standard"),
    ("JTS6200JOL", "Job openings, health care and social assistance", "Health care labor", "standard"),
    ("JTS6200QUR", "Quits rate, health care and social assistance", "Health care labor", "standard"),
    ("JTS6200HIR", "Hires rate, health care and social assistance", "Health care labor", "standard"),
    ("CPIAUCSL", "CPI, all items", "Prices", "standard"),
    ("CPIMEDSL", "CPI, medical care", "Prices", "standard"),
    ("CUSR0000SAM2", "CPI, medical care services", "Prices", "standard"),
    ("CUSR0000SEMD", "CPI, hospital and related services", "Prices", "standard"),
    ("PCU622622", "PPI, hospitals", "Prices", "standard"),
    ("EPUHEALTHCARE", "Economic policy uncertainty index, health care category", "Policy uncertainty", "standard"),
    ("USEPUINDXD", "Economic policy uncertainty index, daily, all categories", "Policy uncertainty", "standard"),
    # employment by setting, same identifier pattern as the home health series that worked
    ("CES6562110001", "Employment, offices of physicians", "Health care labor", "trial"),
    ("CES6562120001", "Employment, offices of dentists", "Health care labor", "trial"),
    ("CES6562140001", "Employment, outpatient care centers", "Health care labor", "trial"),
    ("CES6562150001", "Employment, medical and diagnostic laboratories", "Health care labor", "trial"),
    ("CES6562310001", "Employment, nursing care facilities", "Health care labor", "trial"),
    ("CES6562330001", "Employment, community care facilities for the elderly", "Health care labor", "trial"),
    # wages: replacements for the two identifiers that failed
    ("CES6500000003", "Average hourly earnings, education and health services", "Health care wages", "trial"),
    ("CES6562000008", "Average hourly earnings, production and nonsupervisory, health care", "Health care wages", "trial"),
    ("CES6562100008", "Average hourly earnings, production and nonsupervisory, ambulatory care", "Health care wages", "trial"),
    ("CES6562200008", "Average hourly earnings, production and nonsupervisory, hospitals", "Health care wages", "trial"),
    ("CES6562300008", "Average hourly earnings, production and nonsupervisory, nursing and residential care", "Health care wages", "trial"),
    ("CES6562160008", "Average hourly earnings, production and nonsupervisory, home health care", "Health care wages", "trial"),
    # spending
    ("DHLCRC1M027SBEA", "Personal consumption expenditures, health care services", "Spending", "trial"),
    ("REV621ALLEST144QSA", "Quarterly revenue, ambulatory health care services", "Spending", "trial"),
    ("REV622ALLEST144QSA", "Quarterly revenue, hospitals", "Spending", "trial"),
    ("REV623ALLEST144QSA", "Quarterly revenue, nursing and residential care facilities", "Spending", "trial"),
    ("REV6211ALLEST144QSA", "Quarterly revenue, offices of physicians", "Spending", "trial"),
    ("REV6215ALLEST144QSA", "Quarterly revenue, medical and diagnostic laboratories", "Spending", "trial"),
    ("REV6216ALLEST144QSA", "Quarterly revenue, home health care services", "Spending", "trial"),
]

# ----------------------------------------------------------------------------- rule tagging (same logic used to build the calendar)
BUCKETS = [
    ("IPPS", ["inpatient prospective payment system"]), ("OPPS and ASC", ["outpatient prospective payment"]),
    ("Physician fee schedule", ["physician fee schedule"]), ("Home health", ["home health", "prospective payment"]),
    ("SNF", ["skilled nursing facilit"]), ("IRF", ["inpatient rehabilitation facility"]), ("IPF", ["inpatient psychiatric facilit"]),
    ("Hospice", ["hospice"]), ("ESRD", ["end-stage renal disease"]),
    ("MA and Part D", ["medicare advantage"]), ("MA and Part D", ["policy and technical changes"]),
    ("Exchange", ["payment parameters"]), ("Exchange", ["marketplace integrity"]),
    ("No Surprises Act", ["surprise billing"]), ("No Surprises Act", ["independent dispute resolution"]),
    ("RADV and program integrity", ["risk adjustment data validation"]), ("RADV and program integrity", ["program integrity"]),
    ("RADV and program integrity", ["suspicious"]),
    ("Drug pricing", ["most favored nation"]), ("Drug pricing", ["drug price negotiation"]), ("Drug pricing", ["(globe)"]), ("Drug pricing", ["(guard)"]),
    ("DMEPOS", ["durable medical equipment"]), ("Clinical lab", ["clinical laboratory"]), ("Nursing home staffing", ["minimum staffing"]),
]
ANNUAL_PAT = {
    "IPPS": ["inpatient prospective payment system", "acute care hospitals"],
    "OPPS and ASC": ["outpatient prospective payment", "ambulatory surgical center"],
    "Physician fee schedule": ["payment policies under the physician fee schedule"],
    "Home health": ["home health", "rate update"],
    "SNF": ["skilled nursing facilit", "prospective payment system"],
    "IRF": ["inpatient rehabilitation facility", "prospective payment system"],
    "IPF": ["inpatient psychiatric facilit", "prospective payment system"],
    "Hospice": ["hospice", "wage index"],
    "ESRD": ["end-stage renal disease", "prospective payment system"],
    "MA and Part D": ["policy and technical changes"],
}
YR = re.compile(r"(?:fiscal year|federal fiscal year|calendar year|contract year|rate year|program year|plan year|\bfy\b|\bcy\b|parameters for)\s*\(?(?:fy|cy)?\)?\s*(20\d\d)", re.I)


def classify(title):
    t = (title or "").lower(); best = (10 ** 9, "")
    for label, words in BUCKETS:
        pos = [t.find(w) for w in words]
        if all(p >= 0 for p in pos) and min(pos) < best[0]:
            best = (min(pos), label)
    if best[1]:
        return best[1]
    return "Medicaid" if "medicaid" in t else "Other"


def is_annual(setting, title):
    pats = ANNUAL_PAT.get(setting); t = (title or "").lower()
    return bool(pats) and all(p in t for p in pats) and "remedy" not in t


def payment_year(setting, title, pub):
    m = YR.search(title or "")
    if m:
        return int(m.group(1)), True
    y, mo = int(pub[:4]), int(pub[5:7])
    if setting in ("IPPS", "SNF", "IRF", "IPF", "Hospice"):
        return (y + 1 if mo >= 3 else y), False
    if setting in ("OPPS and ASC", "Physician fee schedule", "Home health", "ESRD"):
        return (y + 1 if mo >= 6 else y), False
    if setting == "MA and Part D":
        return (y + 2 if mo >= 10 else y + 1), False
    return None, False


def kind_of(action):
    a = (action or "").lower().strip()
    if "correct" in a: return "Correction"
    if re.search(r"extension|delay|withdraw|continuation", a): return "Timing or withdrawal"
    if a.startswith(("proposed rule", "proposed rules")): return "Proposed"
    if a.startswith(("final rule", "final rules", "final action")): return "Final"
    if a.startswith("interim final"): return "Interim final"
    if re.search(r"request for information|advance notice", a): return "Request for information"
    return "Other"


def log(msg):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = "%s UTC  %s" % (stamp, msg)
    print(line, flush=True)
    try:
        with open(os.path.join(OUT, "run_log.txt"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def fetch_bytes(url, header_sets, timeout=TIMEOUT, pause=2):
    last = None
    for i, headers in enumerate(header_sets):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(MAX_BYTES)
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")[:120].replace("\n", " ").replace("\r", " ")
            except Exception:
                pass
            last = "HTTP %s %s %s" % (e.code, e.reason, body)
        except Exception as e:
            last = "%s" % e
        if i < len(header_sets) - 1:
            time.sleep(pause)
    raise RuntimeError("no answer after %d attempts: %s" % (len(header_sets), last))


def fetch(url, header_sets, timeout=TIMEOUT):
    return fetch_bytes(url, header_sets, timeout).decode("utf-8", errors="replace")


def write_csv(name, header, rows, mode="w"):
    with open(os.path.join(OUT, name), mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if header:
            w.writerow(header)
        w.writerows(rows)


# ----------------------------------------------------------------------------- 1. Federal Register
FR_FIELDS = ["publication_date", "type", "title", "document_number", "html_url", "comments_close_on", "effective_on", "action"]
FR_DOCS = []   # dicts, kept for the rule text block


def fr_year(yr, fields):
    params = [("per_page", "1000"), ("order", "oldest"),
              ("conditions[agencies][]", "centers-for-medicare-medicaid-services"),
              ("conditions[type][]", "RULE"), ("conditions[type][]", "PRORULE"),
              ("conditions[publication_date][gte]", "%d-01-01" % yr),
              ("conditions[publication_date][lte]", "%d-12-31" % yr)]
    params += [("fields[]", x) for x in fields]
    url = "https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(params)
    docs, pages = [], 0
    while url and pages < 10:
        j = json.loads(fetch(url, UA_NAMED_FIRST))
        docs += j.get("results") or []
        url = j.get("next_page_url"); pages += 1
        time.sleep(0.4)
    return docs


def pull_federal_register():
    this_year = datetime.date.today().year
    fields = FR_FIELDS + ["raw_text_url"]
    for yr in range(START_YEAR, this_year + 1):
        try:
            try:
                docs = fr_year(yr, fields)
            except Exception as e:
                if "raw_text_url" in fields:
                    log("Federal Register %d: retrying without the text link field (%s)" % (yr, e))
                    fields = list(FR_FIELDS)
                    docs = fr_year(yr, fields)
                else:
                    raise
            FR_DOCS.extend(docs)
            log("Federal Register %d: %d CMS rules and proposed rules" % (yr, len(docs)))
        except Exception as e:
            log("Federal Register %d FAILED: %s" % (yr, e))
        rows = []
        for d in FR_DOCS:
            s = classify(d.get("title")); py, _ = payment_year(s, d.get("title"), d.get("publication_date") or "0000-00")
            rows.append((d.get("publication_date"), d.get("type"), s, kind_of(d.get("action")), py if py else "",
                         "Yes" if is_annual(s, d.get("title")) else "", d.get("title"), d.get("document_number"), d.get("html_url"),
                         d.get("comments_close_on"), d.get("effective_on"), d.get("action")))
        write_csv("federal_register_cms_rules.csv", ["publication_date", "type", "setting", "kind", "payment_year", "annual_rule", "title",
                                                     "document_number", "url", "comments_close_on", "effective_on", "action"], rows)
    log("Federal Register total: %d rows" % len(FR_DOCS))


# ----------------------------------------------------------------------------- 2. Coverage
def cms_data_api(dataset_id, params, max_pages=20, size=5000):
    rows, offset = [], 0
    for _ in range(max_pages):
        q = dict(params); q.update({"size": str(size), "offset": str(offset)})
        url = "https://data.cms.gov/data-api/v1/dataset/%s/data?%s" % (dataset_id, urllib.parse.urlencode(q))
        page = json.loads(fetch(url, UA_NAMED_FIRST, timeout=60))
        if not isinstance(page, list) or not page:
            break
        rows += page
        if len(page) < size:
            break
        offset += size
        time.sleep(0.3)
    return rows


def dicts_to_csv(name, rows):
    cols = []
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    write_csv(name, cols, [[r.get(c, "") for c in cols] for r in rows])
    return cols


def pull_medicare_enrollment():
    ds = "d7fabe1e-d19b-4333-9eff-e80e0643f2fd"
    try:
        rows = []
        for level in ("National", "State"):
            got = cms_data_api(ds, {"filter[BENE_GEO_LVL]": level})
            kept = [r for r in got if str(r.get("BENE_GEO_LVL", "")).lower() == level.lower()]
            if got and not kept:
                log("Medicare enrollment: the level filter was not applied for %s, keeping what matched from %d rows" % (level, len(got)))
            rows += kept
        cols = dicts_to_csv("medicare_enrollment.csv", rows)
        log("Medicare enrollment: %d rows, %d columns" % (len(rows), len(cols)))
    except Exception as e:
        log("Medicare enrollment FAILED: %s" % e)


def pull_exchange_enrollment():
    try:
        rows = cms_data_api("1829fdb3-a6f9-4036-856a-3af1f7828c8c", {})
        cols = dicts_to_csv("exchange_effectuated_enrollment.csv", rows)
        log("Exchange effectuated enrollment: %d rows, columns: %s" % (len(rows), ", ".join(cols[:12])))
    except Exception as e:
        log("Exchange effectuated enrollment FAILED: %s" % e)


def pull_medicaid_enrollment():
    ds = "6165f45b-ca93-5bb5-9d06-db29c692a360"
    try:
        url = None
        try:
            meta = json.loads(fetch("https://data.medicaid.gov/api/1/metastore/schemas/dataset/items/%s" % ds, UA_NAMED_FIRST, timeout=60))
            for dist in meta.get("distribution") or []:
                d = dist.get("data", dist) if isinstance(dist, dict) else {}
                if d.get("downloadURL"):
                    url = d["downloadURL"]; break
        except Exception as e:
            log("Medicaid enrollment: could not read the dataset record (%s), trying the direct download" % e)
        if not url:
            url = "https://data.medicaid.gov/api/1/datastore/query/%s/0/download?format=csv" % ds
        text = fetch(url, UA_NAMED_FIRST, timeout=120)
        rdr = csv.reader(text.splitlines())
        header = next(rdr)
        keep = [i for i, h in enumerate(header) if "footnote" not in h.lower() and
                any(k in h.lower() for k in ("state", "reporting period", "final report", "preliminary", "enrollment"))]
        rows = [[r[i] if i < len(r) else "" for i in keep] for r in rdr]
        write_csv("medicaid_chip_enrollment.csv", [header[i] for i in keep], rows)
        log("Medicaid and CHIP enrollment: %d rows, %d of %d columns kept, from %s" % (len(rows), len(keep), len(header), url.split("/")[-1][:60]))
    except Exception as e:
        log("Medicaid and CHIP enrollment FAILED: %s" % e)



# ----------------------------------------------------------------------------- CMS fact sheets for the MA rate notices
MA_FACT_SHEETS = [
    (2016, "https://www.cms.gov/newsroom/fact-sheets/fact-sheet-moving-medicare-advantage-and-part-d-forward-0"),
    (2017, "https://www.cms.gov/newsroom/fact-sheets/2017-medicare-advantage-and-part-d-advance-notice-and-draft-call-letter"),
    (2018, "https://www.cms.gov/newsroom/fact-sheets/2018-medicare-advantage-and-part-d-rate-announcement-and-call-letter-and-request-information"),
    (2019, "https://www.cms.gov/newsroom/fact-sheets/2019-medicare-advantage-and-part-d-rate-announcement-and-call-letter"),
    (2020, "https://www.cms.gov/newsroom/fact-sheets/2020-medicare-advantage-and-part-d-rate-announcement-and-final-call-letter-fact-sheet"),
    (2021, "https://www.cms.gov/newsroom/fact-sheets/2021-medicare-advantage-and-part-d-rate-announcement-fact-sheet"),
    (2022, "https://www.cms.gov/newsroom/fact-sheets/2022-medicare-advantage-and-part-d-rate-announcement-fact-sheet"),
    (2023, "https://www.cms.gov/newsroom/fact-sheets/2023-medicare-advantage-and-part-d-rate-announcement"),
    (2024, "https://www.cms.gov/newsroom/fact-sheets/fact-sheet-2024-medicare-advantage-and-part-d-rate-announcement"),
    (2025, "https://www.cms.gov/newsroom/fact-sheets/2025-medicare-advantage-and-part-d-rate-announcement"),
    (2026, "https://www.cms.gov/newsroom/fact-sheets/2026-medicare-advantage-and-part-d-rate-announcement"),
    (2027, "https://www.cms.gov/newsroom/fact-sheets/2027-medicare-advantage-part-d-rate-announcement"),
]
DATE_RX = re.compile(r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)\.? \d{1,2}, 20\d\d\b")


def page_dates(raw):
    meta = []
    for rx in (r'article:published_time"\s+content="([^"]+)"', r'"datePublished"\s*:\s*"([^"]+)"', r'<time[^>]*datetime="([^"]+)"'):
        meta += re.findall(rx, raw)[:2]
    title = re.search(r"(?is)<title>(.*?)</title>", raw)
    text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", raw))))
    return (title.group(1).strip()[:150] if title else ""), "; ".join(meta[:4]), "; ".join(DATE_RX.findall(text)[:6])


def pull_cms_fact_sheets():
    rows, ok = [], 0
    for yr, url in MA_FACT_SHEETS:
        try:
            title, meta, seen = page_dates(fetch(url, UA_NAMED_FIRST, timeout=40))
            rows.append((yr, url, "ok", title, meta, seen)); ok += 1
        except Exception as e:
            rows.append((yr, url, "FAILED: %s" % str(e)[:120], "", "", ""))
        write_csv("cms_fact_sheet_dates.csv", ["payment_year", "url", "status", "page_title", "dates_in_page_tags", "first_dates_in_text"], rows)
        time.sleep(0.5)
    log("CMS fact sheets: %d of %d pages read" % (ok, len(MA_FACT_SHEETS)))

# ----------------------------------------------------------------------------- 3. CDC flu
def pull_flu():
    this_year = datetime.date.today().year
    url = "https://api.delphi.cmu.edu/epidata/fluview/?" + urllib.parse.urlencode(
        {"regions": "nat", "epiweeks": "%d01-%d53" % (START_YEAR, this_year)})
    try:
        j = json.loads(fetch(url, UA_NAMED_FIRST))
        rows = [(e.get("epiweek"), e.get("wili"), e.get("ili"), e.get("num_ili"), e.get("num_patients"), e.get("release_date")) for e in j.get("epidata") or []]
        write_csv("cdc_ili_national_weekly.csv", ["epiweek", "weighted_ili_pct", "ili_pct", "ili_visits", "total_visits", "release_date"], rows)
        log("CDC ILI: %d weeks (api result %s, %s)" % (len(rows), j.get("result"), j.get("message")))
    except Exception as e:
        log("CDC ILI FAILED: %s" % e)


# ----------------------------------------------------------------------------- 4. FRED
def parse_fred_csv(text, series_id):
    rows = list(csv.reader(text.strip().splitlines()))
    if len(rows) < 2 or len(rows[0]) < 2:
        raise ValueError("answer was not a data file")
    if rows[0][1].strip().upper() != series_id.upper():
        raise ValueError("unexpected header %r" % rows[0])
    out = []
    for r in rows[1:]:
        if len(r) < 2:
            continue
        d, v = r[0].strip(), r[1].strip()
        if v in ("", "."):
            continue
        try:
            out.append((d, float(v)))
        except ValueError:
            continue
    return out


def parse_fred_api(text):
    out = []
    for o in json.loads(text).get("observations") or []:
        v = (o.get("value") or "").strip()
        if v in ("", "."):
            continue
        try:
            out.append((o.get("date"), float(v)))
        except ValueError:
            continue
    return out


def fred_observations(sid, key):
    if key:
        url = "https://api.stlouisfed.org/fred/series/observations?" + urllib.parse.urlencode(
            {"series_id": sid, "api_key": key, "file_type": "json", "observation_start": "%d-01-01" % START_YEAR})
        return parse_fred_api(fetch(url, UA_DEFAULT_FIRST))
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?" + urllib.parse.urlencode({"id": sid, "cosd": "%d-01-01" % START_YEAR})
    return parse_fred_csv(fetch(url, UA_DEFAULT_FIRST), sid)


def pull_fred():
    key = (os.environ.get("FRED_API_KEY") or "").strip()
    log("FRED: using %s" % ("the official API with your key" if key else "the public download with no key"))
    started = time.time(); status, ok, streak = [], 0, 0
    hdr = ["series_id", "description", "group", "standing", "status", "observations", "first_date", "last_date"]
    write_csv("fred_series_long.csv", ["series_id", "date", "value"], [])
    for i, (sid, desc, grp, standing) in enumerate(FRED_SERIES):
        stop = None
        if ok == 0 and streak >= 3: stop = "SKIPPED after repeated failures"
        elif time.time() - started > FRED_BUDGET: stop = "SKIPPED, time budget"
        if stop:
            log("FRED: stopping early (%s)." % stop)
            status += [(s2, d2, g2, st2, stop, 0, "", "") for s2, d2, g2, st2 in FRED_SERIES[i:]]
            break
        try:
            obs = fred_observations(sid, key)
            write_csv("fred_series_long.csv", None, [(sid, d, v) for d, v in obs], mode="a")
            status.append((sid, desc, grp, standing, "ok", len(obs), obs[0][0] if obs else "", obs[-1][0] if obs else ""))
            ok += 1; streak = 0
            log("FRED %s: %d observations" % (sid, len(obs)))
        except Exception as e:
            streak += 1
            status.append((sid, desc, grp, standing, "FAILED: %s" % str(e)[:140], 0, "", ""))
            log("FRED %s FAILED (%s identifier): %s" % (sid, standing, str(e)[:140]))
        write_csv("fred_series_status.csv", hdr, status)
        time.sleep(0.5)
    write_csv("fred_series_status.csv", hdr, status)
    log("FRED total: %d of %d series received" % (ok, len(FRED_SERIES)))


# ----------------------------------------------------------------------------- 5. Rule text
PCT = re.compile(r"-?\d+(?:\.\d+)?\s*percent", re.I)
USD = re.compile(r"\$\s?\d+\.\d+")
PATTERNS = [
    # label, words that must appear, value that must appear, how many to keep from the start of the document, how many from the end
    ("aggregate change", [re.compile(r"\b(aggregate|overall|total|net)\b", re.I), re.compile(r"\b(increase|decrease|reduction|impact)", re.I)], PCT, 25, 10),
    ("dollar and percent", [re.compile(r"\b(million|billion)\b", re.I)], re.compile(r"\(\s*-?\d+(?:\.\d+)?\s*percent\s*\)", re.I), 14, 10),
    ("update factor", [re.compile(r"(payment update|applicable percentage increase|update factor|annual update|payment rate update|increase factor|productivity-adjusted)", re.I)], PCT, 14, 6),
    ("market basket", [re.compile(r"market basket", re.I)], PCT, 8, 3),
    ("conversion factor", [re.compile(r"conversion factor", re.I)], USD, 10, 3),
    ("base rate", [re.compile(r"base rate", re.I)], USD, 8, 3),
    ("home health adjustment", [re.compile(r"(behavior|permanent|temporary).{0,60}adjustment", re.I)], PCT, 10, 3),
]
SPLIT = re.compile(r"(?<=[a-z0-9\)%\]])\.\s+(?=[A-Z\[\(])")


def clean_text(raw):
    t = raw
    if "<" in t[:2000] and ("<pre" in t.lower() or "<html" in t.lower()):
        t = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
        t = re.sub(r"<[^>]+>", " ", t)
    t = html.unescape(t)
    t = re.sub(r"\[\[Page \d+\]\]", " ", t)
    return re.sub(r"\s+", " ", t)


def extract(text):
    out = []
    m = re.search(r"SUMMARY:\s*(.{20,2500}?)\s*(DATES:|ADDRESSES:|FOR FURTHER INFORMATION)", text)
    if m:
        out.append(("summary", 0, 0.0, m.group(1)[:2500]))
    sents = SPLIT.split(text); n = max(len(text), 1); pos = 0; hits = {p[0]: [] for p in PATTERNS}
    for s in sents:
        start = pos; pos += len(s) + 2
        if len(s) < 25 or "percent" not in s and "$" not in s:
            continue
        for label, words, value, _, _ in PATTERNS:
            if value.search(s) and all(w.search(s) for w in words):
                hits[label].append((start / n, s.strip()[:420]))
    seen = set()
    for label, words, value, first, last in PATTERNS:
        h = hits[label]; pick = h[:first] + (h[-last:] if len(h) > first else [])
        for k, (frac, s) in enumerate(pick):
            if s in seen:
                continue
            seen.add(s); out.append((label, k + 1, round(frac, 4), s))
    return out


def calendar_docs():
    """One proposed and one final document per setting and payment year, picked the same way as the calendar."""
    groups = {}
    for d in FR_DOCS:
        title, pub = d.get("title") or "", d.get("publication_date") or ""
        s = classify(title)
        if not is_annual(s, title) or not pub:
            continue
        py, named = payment_year(s, title, pub)
        k = kind_of(d.get("action"))
        stage = "Proposed" if (k == "Proposed" and d.get("type") == "Proposed Rule") else ("Final" if (k == "Final" and d.get("type") == "Rule") else None)
        if py is None or stage is None:
            continue
        groups.setdefault((s, py, stage), []).append((pub, named, d))
    picks = []
    for (s, py, stage), lst in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1], x[0][2])):
        named = [x for x in lst if x[1]]
        pool = named if named else lst
        pub, _, d = sorted(pool, key=lambda x: x[0])[0]
        picks.append((s, py, stage, pub, d))
    return picks


def pull_rule_text():
    picks = calendar_docs()
    log("Rule text: %d documents to read" % len(picks))
    started = time.time(); done = 0
    write_csv("rule_text_extracts.csv", ["setting", "payment_year", "stage", "publication_date", "document_number", "label", "order", "position_in_document", "text"], [])
    st_hdr = ["setting", "payment_year", "stage", "publication_date", "document_number", "status", "characters", "extracts", "url"]
    status = []
    for s, py, stage, pub, d in picks:
        num = d.get("document_number") or ""
        url = d.get("raw_text_url") or "https://www.federalregister.gov/documents/full_text/text/%s/%s.txt" % (pub.replace("-", "/"), num)
        if time.time() - started > RULE_TEXT_BUDGET:
            status.append((s, py, stage, pub, num, "SKIPPED, time budget", 0, 0, url)); continue
        try:
            text = clean_text(fetch_bytes(url, UA_NAMED_FIRST, timeout=90).decode("utf-8", errors="replace"))
            ex = extract(text)
            write_csv("rule_text_extracts.csv", None, [(s, py, stage, pub, num, lab, k, frac, t) for lab, k, frac, t in ex], mode="a")
            status.append((s, py, stage, pub, num, "ok", len(text), len(ex), url)); done += 1
        except Exception as e:
            status.append((s, py, stage, pub, num, "FAILED: %s" % str(e)[:140], 0, 0, url))
            log("Rule text %s %s %s FAILED: %s" % (s, py, stage, str(e)[:140]))
        if len(status) % 20 == 0:
            write_csv("rule_text_status.csv", st_hdr, status)
            log("Rule text: %d of %d read" % (done, len(picks)))
        time.sleep(0.3)
    write_csv("rule_text_status.csv", st_hdr, status)
    log("Rule text total: %d of %d documents read" % (done, len(picks)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start, version 3. Pulling from %d." % START_YEAR)
    blocks = (("Federal Register", pull_federal_register), ("Medicaid enrollment", pull_medicaid_enrollment),
              ("Medicare enrollment", pull_medicare_enrollment), ("Exchange enrollment", pull_exchange_enrollment),
              ("CDC ILI", pull_flu), ("CMS fact sheets", pull_cms_fact_sheets), ("FRED", pull_fred), ("Rule text", pull_rule_text))
    for name, fn in blocks:
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, e))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
