#!/usr/bin/env python3
"""
External factors pull for the healthcare services return drivers study.

Pulls public data only, with no API keys and no extra packages:
  1. FRED series (rates, credit, labor, health care labor, prices, policy uncertainty)
  2. CDC national influenza-like illness by week (via the CMU Delphi Epidata API)
  3. Federal Register: every CMS proposed and final rule, with publication dates

Outputs go to the "output" folder:
  fred_series_long.csv, fred_series_status.csv,
  cdc_ili_national_weekly.csv,
  federal_register_cms_rules.csv,
  run_log.txt

One failed source or series never stops the run. Check run_log.txt and
fred_series_status.csv to see what came back.
"""
import csv, json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error

START_YEAR = 2015
OUT = "output"
UA = {"User-Agent": "Mozilla/5.0 (external-factors research pull)"}
LOG = []

FRED_SERIES = [
    # id, description, group
    ("DGS10", "10-year Treasury yield", "Rates"),
    ("DGS2", "2-year Treasury yield", "Rates"),
    ("DFF", "Effective federal funds rate", "Rates"),
    ("T10Y2Y", "10-year minus 2-year Treasury spread", "Rates"),
    ("BAMLH0A0HYM2", "US high yield option-adjusted spread", "Credit"),
    ("BAMLC0A0CM", "US investment grade corporate option-adjusted spread", "Credit"),
    ("VIXCLS", "VIX", "Market"),
    ("DTWEXBGS", "Broad trade-weighted US dollar index", "Market"),
    ("UNRATE", "Unemployment rate", "Labor"),
    ("PAYEMS", "Total nonfarm payrolls", "Labor"),
    ("ICSA", "Initial jobless claims", "Labor"),
    ("CES0500000003", "Average hourly earnings, total private", "Labor"),
    ("ECIWAG", "Employment cost index, wages and salaries, private industry", "Labor"),
    ("JTSJOL", "Job openings, total nonfarm", "Labor"),
    ("CES6562000001", "Employment, health care", "Health care labor"),
    ("CES6562100001", "Employment, ambulatory health care services", "Health care labor"),
    ("CES6562200001", "Employment, hospitals", "Health care labor"),
    ("CES6562300001", "Employment, nursing and residential care facilities", "Health care labor"),
    ("CES6562160001", "Employment, home health care services", "Health care labor"),
    ("CES6562000003", "Average hourly earnings, health care", "Health care labor"),
    ("CES6562200003", "Average hourly earnings, hospitals", "Health care labor"),
    ("JTS6200JOL", "Job openings, health care and social assistance", "Health care labor"),
    ("JTS6200QUR", "Quits rate, health care and social assistance", "Health care labor"),
    ("JTS6200HIR", "Hires rate, health care and social assistance", "Health care labor"),
    ("CPIAUCSL", "CPI, all items", "Prices"),
    ("CPIMEDSL", "CPI, medical care", "Prices"),
    ("CUSR0000SAM2", "CPI, medical care services", "Prices"),
    ("CUSR0000SEMD", "CPI, hospital and related services", "Prices"),
    ("PCU622622", "PPI, hospitals", "Prices"),
    ("EPUHEALTHCARE", "Economic policy uncertainty index, health care category", "Policy uncertainty"),
    ("USEPUINDXD", "Economic policy uncertainty index, daily, all categories", "Policy uncertainty"),
]

RULE_BUCKETS = [
    # label, words that must all appear in the title (lower case)
    ("IPPS", ["inpatient prospective payment"]),
    ("OPPS and ASC", ["outpatient prospective payment"]),
    ("Physician fee schedule", ["physician fee schedule"]),
    ("Home health", ["home health"]),
    ("SNF", ["skilled nursing facilit"]),
    ("IRF", ["inpatient rehabilitation facility"]),
    ("IPF", ["inpatient psychiatric facilit"]),
    ("Hospice", ["hospice"]),
    ("ESRD", ["end-stage renal disease"]),
    ("MA and Part D", ["medicare advantage"]),
    ("Exchange payment notice", ["notice of benefit and payment parameters"]),
    ("Medicaid", ["medicaid"]),
]


def log(msg):
    stamp = datetime.datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S")
    line = "%s UTC  %s" % (stamp, msg)
    print(line, flush=True)
    LOG.append(line)


def fetch(url, tries=3, pause=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                return r.read().decode("utf-8", errors="replace")
        except Exception as e:  # network errors, timeouts, HTTP errors
            last = e
            time.sleep(pause * (i + 1))
    raise RuntimeError("failed after %d tries: %s" % (tries, last))


def parse_fred_csv(text, series_id):
    """Returns a list of (date, value). Raises ValueError if the text is not a FRED csv."""
    rows = list(csv.reader(text.strip().splitlines()))
    if len(rows) < 2 or len(rows[0]) < 2:
        raise ValueError("not a csv")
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


def pull_fred():
    data, status = [], []
    for sid, desc, grp in FRED_SERIES:
        url = "https://fred.stlouisfed.org/graph/fredgraph.csv?" + urllib.parse.urlencode(
            {"id": sid, "cosd": "%d-01-01" % START_YEAR})
        try:
            obs = parse_fred_csv(fetch(url), sid)
            for d, v in obs:
                data.append((sid, d, v))
            status.append((sid, desc, grp, "ok", len(obs), obs[0][0] if obs else "", obs[-1][0] if obs else ""))
            log("FRED %s: %d observations" % (sid, len(obs)))
        except Exception as e:
            status.append((sid, desc, grp, "FAILED: %s" % e, 0, "", ""))
            log("FRED %s FAILED: %s" % (sid, e))
        time.sleep(0.6)
    with open(os.path.join(OUT, "fred_series_long.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["series_id", "date", "value"]); w.writerows(data)
    with open(os.path.join(OUT, "fred_series_status.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["series_id", "description", "group", "status", "observations", "first_date", "last_date"]); w.writerows(status)


def parse_fluview(text):
    j = json.loads(text)
    rows = []
    for e in j.get("epidata") or []:
        rows.append((e.get("epiweek"), e.get("wili"), e.get("ili"), e.get("num_ili"), e.get("num_patients"), e.get("release_date")))
    return j.get("result"), j.get("message"), rows


def pull_flu():
    this_year = datetime.date.today().year
    url = "https://api.delphi.cmu.edu/epidata/fluview/?" + urllib.parse.urlencode(
        {"regions": "nat", "epiweeks": "%d01-%d53" % (START_YEAR, this_year)})
    try:
        result, message, rows = parse_fluview(fetch(url))
        with open(os.path.join(OUT, "cdc_ili_national_weekly.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["epiweek", "weighted_ili_pct", "ili_pct", "ili_visits", "total_visits", "release_date"])
            w.writerows(rows)
        log("CDC ILI: %d weeks (api result %s, %s)" % (len(rows), result, message))
    except Exception as e:
        log("CDC ILI FAILED: %s" % e)


def bucket(title):
    t = (title or "").lower()
    for label, words in RULE_BUCKETS:
        if all(w in t for w in words):
            return label
    return ""


def parse_fr_page(text):
    j = json.loads(text)
    rows = []
    for d in j.get("results") or []:
        rows.append((d.get("publication_date"), d.get("type"), bucket(d.get("title")), d.get("title"),
                     d.get("document_number"), d.get("html_url"), d.get("comments_close_on"),
                     d.get("effective_on"), d.get("action")))
    return rows, j.get("next_page_url"), j.get("count")


def pull_federal_register():
    rows = []
    this_year = datetime.date.today().year
    fields = ["publication_date", "type", "title", "document_number", "html_url", "comments_close_on", "effective_on", "action"]
    for yr in range(START_YEAR, this_year + 1):
        params = [("per_page", "1000"), ("order", "oldest"),
                  ("conditions[agencies][]", "centers-for-medicare-medicaid-services"),
                  ("conditions[type][]", "RULE"), ("conditions[type][]", "PRORULE"),
                  ("conditions[publication_date][gte]", "%d-01-01" % yr),
                  ("conditions[publication_date][lte]", "%d-12-31" % yr)]
        params += [("fields[]", x) for x in fields]
        url = "https://www.federalregister.gov/api/v1/documents.json?" + urllib.parse.urlencode(params)
        n, pages = 0, 0
        try:
            while url and pages < 10:
                page_rows, url, count = parse_fr_page(fetch(url))
                rows += page_rows; n += len(page_rows); pages += 1
                time.sleep(0.5)
            log("Federal Register %d: %d CMS rules and proposed rules" % (yr, n))
        except Exception as e:
            log("Federal Register %d FAILED: %s" % (yr, e))
    with open(os.path.join(OUT, "federal_register_cms_rules.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["publication_date", "type", "payment_system", "title", "document_number", "url", "comments_close_on", "effective_on", "action"])
        w.writerows(rows)


def main():
    os.makedirs(OUT, exist_ok=True)
    log("Start. Pulling from %d." % START_YEAR)
    for name, fn in (("FRED", pull_fred), ("CDC ILI", pull_flu), ("Federal Register", pull_federal_register)):
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, e))
    log("Done.")
    with open(os.path.join(OUT, "run_log.txt"), "w") as f:
        f.write("\n".join(LOG) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
