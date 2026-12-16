#!/usr/bin/env python3
"""
External factors pull for the healthcare services return drivers study. Version 2.

Pulls public data only, with no extra packages:
  1. Federal Register: every CMS proposed and final rule, with publication dates
  2. CDC national influenza-like illness by week (via the CMU Delphi Epidata API)
  3. FRED series (rates, credit, labor, health care labor, prices, policy uncertainty)

What changed from version 1:
  - FRED is asked without a custom User-Agent. FRED stalls requests from GitHub
    runners that carry a custom or browser-style User-Agent, which is why every
    series timed out on the first run.
  - FRED now runs last, so a FRED problem can no longer block the other sources.
  - Every file is written as the run goes, so a cancelled run still leaves output.
  - Short timeouts, and FRED is skipped after three straight failures.
  - If a repository secret named FRED_API_KEY exists, the official FRED API is used.

Outputs go to the "output" folder:
  federal_register_cms_rules.csv, cdc_ili_national_weekly.csv,
  fred_series_long.csv, fred_series_status.csv, run_log.txt
"""
import csv, json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error

START_YEAR = 2015
OUT = "output"
TIMEOUT = 25                 # seconds per request
FRED_BUDGET = 12 * 60        # seconds allowed for the whole FRED block
T0 = time.time()

# Header sets to try, in order. None means send no User-Agent header at all,
# which lets Python identify itself in its default way.
UA_DEFAULT_FIRST = [None, {"User-Agent": "curl/8.5.0"}]
UA_NAMED_FIRST = [{"User-Agent": "external-factors-research-pull/2.0"}, None, {"User-Agent": "curl/8.5.0"}]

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
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = "%s UTC  %s" % (stamp, msg)
    print(line, flush=True)
    try:
        with open(os.path.join(OUT, "run_log.txt"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def fetch(url, header_sets, pause=2):
    """Tries the url once with each header set. Returns the text or raises RuntimeError."""
    last = None
    for i, headers in enumerate(header_sets):
        try:
            req = urllib.request.Request(url, headers=headers or {})
            with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
                return r.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read().decode("utf-8", errors="replace")[:160].replace("\n", " ")
            except Exception:
                pass
            last = "HTTP %s %s %s" % (e.code, e.reason, body)
        except Exception as e:  # timeouts and network errors
            last = "%s" % e
        if i < len(header_sets) - 1:
            time.sleep(pause)
    raise RuntimeError("no answer after %d attempts: %s" % (len(header_sets), last))


# ----------------------------------------------------------------------------- Federal Register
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


def write_fr(rows):
    with open(os.path.join(OUT, "federal_register_cms_rules.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["publication_date", "type", "payment_system", "title", "document_number", "url",
                    "comments_close_on", "effective_on", "action"])
        w.writerows(rows)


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
                page_rows, url, count = parse_fr_page(fetch(url, UA_NAMED_FIRST))
                rows += page_rows; n += len(page_rows); pages += 1
                time.sleep(0.4)
            log("Federal Register %d: %d CMS rules and proposed rules" % (yr, n))
        except Exception as e:
            log("Federal Register %d FAILED: %s" % (yr, e))
        write_fr(rows)
    log("Federal Register total: %d rows" % len(rows))


# ----------------------------------------------------------------------------- CDC flu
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
        result, message, rows = parse_fluview(fetch(url, UA_NAMED_FIRST))
        with open(os.path.join(OUT, "cdc_ili_national_weekly.csv"), "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["epiweek", "weighted_ili_pct", "ili_pct", "ili_visits", "total_visits", "release_date"])
            w.writerows(rows)
        log("CDC ILI: %d weeks (api result %s, %s)" % (len(rows), result, message))
    except Exception as e:
        log("CDC ILI FAILED: %s" % e)


# ----------------------------------------------------------------------------- FRED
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
    j = json.loads(text)
    out = []
    for o in j.get("observations") or []:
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
    url = "https://fred.stlouisfed.org/graph/fredgraph.csv?" + urllib.parse.urlencode(
        {"id": sid, "cosd": "%d-01-01" % START_YEAR})
    return parse_fred_csv(fetch(url, UA_DEFAULT_FIRST), sid)


def write_fred_status(status):
    with open(os.path.join(OUT, "fred_series_status.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["series_id", "description", "group", "status", "observations", "first_date", "last_date"])
        w.writerows(status)


def pull_fred():
    key = (os.environ.get("FRED_API_KEY") or "").strip()
    log("FRED: using %s" % ("the official API with your key" if key else "the public download with no key"))
    started = time.time()
    status, ok, streak = [], 0, 0
    long_path = os.path.join(OUT, "fred_series_long.csv")
    with open(long_path, "w", newline="") as f:
        csv.writer(f).writerow(["series_id", "date", "value"])
    for i, (sid, desc, grp) in enumerate(FRED_SERIES):
        if ok == 0 and streak >= 3:
            log("FRED: three straight failures and nothing received, so the remaining series are skipped. "
                "Add a FRED_API_KEY secret as described in the how-to file and run again.")
            for sid2, desc2, grp2 in FRED_SERIES[i:]:
                status.append((sid2, desc2, grp2, "SKIPPED after repeated failures", 0, "", ""))
            break
        if time.time() - started > FRED_BUDGET:
            log("FRED: time budget used, remaining series skipped.")
            for sid2, desc2, grp2 in FRED_SERIES[i:]:
                status.append((sid2, desc2, grp2, "SKIPPED, time budget", 0, "", ""))
            break
        try:
            obs = fred_observations(sid, key)
            with open(long_path, "a", newline="") as f:
                csv.writer(f).writerows([(sid, d, v) for d, v in obs])
            status.append((sid, desc, grp, "ok", len(obs), obs[0][0] if obs else "", obs[-1][0] if obs else ""))
            ok += 1; streak = 0
            log("FRED %s: %d observations" % (sid, len(obs)))
        except Exception as e:
            streak += 1
            status.append((sid, desc, grp, "FAILED: %s" % e, 0, "", ""))
            log("FRED %s FAILED: %s" % (sid, e))
        write_fred_status(status)
        time.sleep(0.5)
    write_fred_status(status)
    log("FRED total: %d of %d series received" % (ok, len(FRED_SERIES)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start, version 2. Pulling from %d." % START_YEAR)
    for name, fn in (("Federal Register", pull_federal_register), ("CDC ILI", pull_flu), ("FRED", pull_fred)):
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, e))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
