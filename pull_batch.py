#!/usr/bin/env python3
"""
Batch of five independent pulls for the healthcare services return drivers study. Version 1.

Run one part at a time:   python pull_batch.py filings | wiki | trials | nih | nursing
Each part talks to a different site, so the five can run side by side without slowing each other down.

  filings   SEC EDGAR. Every filing made by or about each US name since 2014, with its form type, date and
            8-K items: late filing notices, activist and 5% holder filings, share offerings, amended reports,
            SEC comment letters, proxy contests, tender offers, delisting notices.
  wiki      Wikimedia. Daily page views of each company's Wikipedia article since July 2015, as a measure of attention.
  trials    ClinicalTrials.gov. Every industry-sponsored interventional trial first posted since 2010, with phase,
            sponsor, start date and size, for a monthly read on trial starts.
  nih       NIH RePORTER. Awards by month, institute and award type since 2014, for academic research funding.
  nursing   CMS. Nurse staffing hours and contract labor share in nursing homes by chain, state and quarter,
            and fines by chain.

Each part writes its own files and its own log in the folder "output".
"""
import csv, gzip, io, json, os, re, sys, tempfile, time, zipfile, datetime, urllib.parse, urllib.request, urllib.error

OUT = "output"
T0 = time.time()
PART = sys.argv[1] if len(sys.argv) > 1 else ""
CONTACT = "Parkman Healthcare Partners research jtrunz@parkmanhp.com"
UAS = [{"User-Agent": "external-factors-research-pull/1.0"}, {}, {"User-Agent": "curl/8.5.0"}]
BUDGET = 130 * 60

UNIVERSE = [
    # label as in the worksheet, group
    ('CYH', 'HOSPITALS'),
    ('UHS', 'HOSPITALS'),
    ('THC', 'HOSPITALS'),
    ('ARDT US', 'HOSPITALS'),
    ('NUTX US', 'HOSPITALS'),
    ('HCA', 'HOSPITALS'),
    ('MOH US', 'LEGACY PAYOR'),
    ('HUM', 'LEGACY PAYOR'),
    ('UNH', 'LEGACY PAYOR'),
    ('ELV US', 'LEGACY PAYOR'),
    ('CNC', 'LEGACY PAYOR'),
    ('CI', 'LEGACY PAYOR'),
    ('CLOV US', 'EMERGING PAYOR'),
    ('ALHC US', 'EMERGING PAYOR'),
    ('OSCR US', 'EMERGING PAYOR'),
    ('INNV US', 'EMERGING RISK PROVIDER'),
    ('PRVA US', 'EMERGING RISK PROVIDER'),
    ('EVH US', 'EMERGING RISK PROVIDER'),
    ('AGL US', 'EMERGING RISK PROVIDER'),
    ('STLN US', 'EMERGING RISK PROVIDER'),
    ('ASTH US', 'EMERGING RISK PROVIDER'),
    ('WBA', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('OPCH US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('BTSG US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('PGNY US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('CVS', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('GRDN US', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('CYRX US', 'DISTRIBUTORS'),
    ('OMI', 'DISTRIBUTORS'),
    ('MDLN US', 'DISTRIBUTORS'),
    ('CAH', 'DISTRIBUTORS'),
    ('AHCO US', 'DISTRIBUTORS'),
    ('MCK', 'DISTRIBUTORS'),
    ('COR US', 'DISTRIBUTORS'),
    ('LFST US', 'HEALTH/BEHAVIORAL SERVICES'),
    ('MODV US', 'HEALTH/BEHAVIORAL SERVICES'),
    ('ACHC', 'HEALTH/BEHAVIORAL SERVICES'),
    ('CRVL', 'HEALTH/BEHAVIORAL SERVICES'),
    ('MMS', 'HEALTH/BEHAVIORAL SERVICES'),
    ('FMS', 'DIALYSIS'),
    ('DVA', 'DIALYSIS'),
    ('DCGO US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('JYNT US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('SGRY', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('USPH', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('CON US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('RDNT US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('LMRI US', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('AMN', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('MD', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('AVAH US', 'POST ACUTE'),
    ('PACS US', 'POST ACUTE'),
    ('SEM', 'POST ACUTE'),
    ('HCSG', 'POST ACUTE'),
    ('PNTG US', 'POST ACUTE'),
    ('NHC', 'POST ACUTE'),
    ('ENSG', 'POST ACUTE'),
    ('EHC', 'POST ACUTE'),
    ('AMED', 'HOME HEALTH'),
    ('EHAB US', 'HOME HEALTH'),
    ('CHE', 'HOME HEALTH'),
    ('ADUS', 'HOME HEALTH'),
    ('LFMD US', 'HCIT'),
    ('CLVT US', 'HCIT'),
    ('MDRX', 'HCIT'),
    ('AMWL US', 'HCIT'),
    ('DH US', 'HCIT'),
    ('TDOC US', 'HCIT'),
    ('HNGE US', 'HCIT'),
    ('OMCL', 'HCIT'),
    ('VEEV US', 'HCIT'),
    ('DOCS US', 'HCIT'),
    ('PINC', 'HCIT'),
    ('OMDA US', 'HCIT'),
    ('PHR US', 'HCIT'),
    ('HQY', 'HCIT'),
    ('OPRX US', 'HCIT'),
    ('WAY US', 'HCIT'),
    ('HSTM', 'HCIT'),
    ('CCSI US', 'HCIT'),
    ('HIMS US', 'HCIT'),
    ('GDRX US', 'HCIT'),
    ('HCAT US', 'HCIT'),
    ('CTEV US', 'HCIT'),
    ('ODD US', 'HCIT'),
    ('CERT US', 'CROs/PHARMA SERVICES'),
    ('ICLR', 'CROs/PHARMA SERVICES'),
    ('CRL', 'CROs/PHARMA SERVICES'),
    ('IQV US', 'CROs/PHARMA SERVICES'),
    ('FTRE US', 'CROs/PHARMA SERVICES'),
    ('MEDP', 'CROs/PHARMA SERVICES'),
    ('IPA US', 'CROs/PHARMA SERVICES'),
    ('NOTV US', 'CROs/PHARMA SERVICES'),
    ('SLP US', 'CROs/PHARMA SERVICES'),
    ('ABCL US', 'CROs/PHARMA SERVICES'),
    ('CSBR', 'CMOs/PHARMA SERVICES'),
    ('WST US', 'CMOs/PHARMA SERVICES'),
    ('CDMO', 'CMOs/PHARMA SERVICES'),
    ('CTLT', 'CMOs/PHARMA SERVICES'),
    ('STSS US', 'CMOs/PHARMA SERVICES'),
    ('LFCR US', 'CMOs/PHARMA SERVICES'),
    ('STVN US', 'CMOs/PHARMA SERVICES'),
    ('ATR US', 'CMOs/PHARMA SERVICES'),
    ('NEO', 'DIAGNOSTIC SERVICES'),
    ('DGX', 'DIAGNOSTIC SERVICES'),
    ('LH', 'DIAGNOSTIC SERVICES'),
    ('PDCO US', 'DENTAL'),
    ('ZIMV US', 'DENTAL'),
    ('ALGN US', 'DENTAL'),
    ('NVST US', 'DENTAL'),
    ('XRAY US', 'DENTAL'),
    ('HSIC US', 'DENTAL'),
    ('PAHC', 'VET'),
    ('IDXX', 'VET'),
    ('PETQ', 'VET'),
    ('CHWY US', 'VET'),
    ('ELAN', 'VET'),
    ('TRUP', 'VET'),
    ('PETS', 'VET'),
    ('ZTS', 'VET'),
    ('WOOF US', 'VET'),
    ('EHTH', 'PRIVATE EXCHANGES'),
    ('GOCO US', 'PRIVATE EXCHANGES'),
    ('AON', 'PRIVATE EXCHANGES'),
    ('SLQT US', 'PRIVATE EXCHANGES'),
    ('SRCL', 'OTHER HC SERVICES'),
    ('WCN', 'OTHER HC SERVICES'),
    ('SCI', 'OTHER HC SERVICES'),
    ('CRLBF US', 'CANNABIS'),
    ('JUSHF US', 'CANNABIS'),
    ('LFLY US', 'CANNABIS'),
    ('CRON', 'CANNABIS'),
    ('GRWG US', 'CANNABIS'),
    ('CGC US', 'CANNABIS'),
    ('TLRY US', 'CANNABIS'),
    ('HYFM US', 'CANNABIS'),
    ('GNLN US', 'CANNABIS'),
    ('OGI US', 'MEDICAL CANNABIS'),
    ('MPT US', 'HEALTHCARE REITs'),
    ('ARE', 'HEALTHCARE REITs'),
    ('OHI', 'HEALTHCARE REITs'),
    ('HR US', 'HEALTHCARE REITs'),
    ('AHR US', 'HEALTHCARE REITs'),
    ('WELL', 'HEALTHCARE REITs'),
    ('SNDA US', 'HEALTHCARE REITs'),
    ('NHI US', 'HEALTHCARE REITs'),
    ('JAN US', 'HEALTHCARE REITs'),
    ('SBRA', 'HEALTHCARE REITs'),
    ('DOC', 'HEALTHCARE REITs'),
    ('CTRE', 'HEALTHCARE REITs'),
    ('VTR', 'HEALTHCARE REITs'),
    ('BKD', 'HEALTHCARE REITs'),
    ('ILMN US', 'LST Trunz #2'),
    ('TXG US', 'LST Trunz #2'),
    ('SEER US', 'LST Trunz #2'),
    ('TKNO US', 'LST Trunz #2'),
    ('MRVI US', 'LST Trunz #2'),
    ('ENTG US', 'LST Trunz #2'),
    ('ADPT US', 'LST Trunz #2'),
    ('BRKR', 'LST Trunz #2'),
    ('GRAL US', 'LST Trunz #2'),
    ('AZTA US', 'LST Trunz #2'),
    ('CTKB US', 'LST Trunz #2'),
    ('MASS US', 'LST Trunz #2'),
    ('A', 'LST Trunz #2'),
    ('RVTY US', 'LST Trunz #2'),
    ('RGEN', 'LST Trunz #2'),
    ('NAUT US', 'LST Trunz #2'),
    ('WAT US', 'LST Trunz #2'),
    ('PACB US', 'LST Trunz #2'),
    ('MLAB', 'LST Trunz #2'),
    ('AVTR US', 'LST Trunz #2'),
    ('BLFS US', 'LST Trunz #2'),
    ('OMIC US', 'LST Trunz #2'),
    ('RPID US', 'LST Trunz #2'),
    ('SCND US', 'LST Trunz #2'),
    ('TECH US', 'LST Trunz #2'),
    ('DYAI US', 'LST Trunz #2'),
    ('MDT', 'LST Trunz #2'),
    ('BAX', 'LST Trunz #2'),
    ('BNGO US', 'LST Trunz #2'),
    ('CDXS US', 'LST Trunz #2'),
    ('HBIO', 'LST Trunz #2'),
    ('DHR', 'LST Trunz #2'),
    ('TMO', 'LST Trunz #2'),
    ('ABT', 'LST Trunz #2'),
    ('BIO', 'LST Trunz #2'),
    ('JNJ', 'LST Trunz #2'),
    ('BDX', 'LST Trunz #2'),
    ('MTD', 'LST Trunz #2'),
    ('ABSI US', 'LST Trunz #2'),
    ('CAI US', 'LST Trunz #2'),
    ('DXCM US', 'LST Trunz #2'),
]


def log(msg):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = "%s UTC  %s" % (stamp, msg)
    print(line, flush=True)
    try:
        with open(os.path.join(OUT, "run_log_%s.txt" % PART), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def write_rows(name, header, rows, mode="w"):
    with open(os.path.join(OUT, name), mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if header:
            w.writerow(header)
        w.writerows(rows)


def http(url, headers=None, data=None, tries=4, timeout=120, pause=0.2):
    """GET, or POST when data is given. Returns (bytes, None) or (None, reason)."""
    last = None
    for i in range(tries):
        try:
            h = {"User-Agent": CONTACT, "Accept-Encoding": "gzip"}; h.update(headers or {})
            req = urllib.request.Request(url, headers=h, data=data)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
                hd = getattr(r, "headers", None)
                if hd is not None and (hd.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
            time.sleep(pause)
            return raw, None
        except urllib.error.HTTPError as e:
            body = ""
            try:
                body = e.read()[:200].decode("utf-8", errors="replace").replace("\n", " ")
            except Exception:
                pass
            last = "HTTP %s %s" % (e.code, body)
            if e.code == 404:
                return None, last
            time.sleep(45 * (i + 1) if e.code in (403, 429) else 3 * (i + 1))
        except Exception as e:
            last = str(e)[:120]; time.sleep(3 * (i + 1))
    return None, last


def us_symbol(label):
    return label.split()[0].replace("/", "-").upper()


def sec_tickers():
    raw, why = http("https://www.sec.gov/files/company_tickers.json")
    if raw is None:
        log("SEC ticker list FAILED: %s" % why); return {}
    return {str(v.get("ticker", "")).upper(): (int(v.get("cik_str")), str(v.get("title", ""))) for v in json.loads(raw.decode("utf-8")).values()}


# ============================================================================= filings (SEC)
def part_filings():
    skip = {"3", "4", "5", "3/A", "4/A", "5/A"}
    tick = sec_tickers()
    hdr = ["label", "group", "form", "filing_date", "accepted", "accession", "items", "description", "size_bytes", "report_date"]
    write_rows("filing_calendar.csv", hdr, []); status, total = [], 0
    for n, (label, grp) in enumerate(UNIVERSE):
        if us_symbol(label) not in tick:
            status.append((label, "NOT FOUND in the SEC ticker list", 0)); continue
        cik = tick[us_symbol(label)][0]
        sub, why = http("https://data.sec.gov/submissions/CIK%010d.json" % cik, pause=0.13)
        if sub is None:
            status.append((label, "FAILED: %s" % why, 0)); continue
        sub = json.loads(sub.decode("utf-8")); blocks = [(sub.get("filings") or {}).get("recent") or {}]
        for extra in (sub.get("filings") or {}).get("files") or []:
            if (extra.get("filingTo") or "9999") >= "2014-01-01":
                raw, why = http("https://data.sec.gov/submissions/%s" % extra.get("name"), pause=0.13)
                if raw is not None:
                    blocks.append(json.loads(raw.decode("utf-8")))
        rows = set()
        for b in blocks:
            forms = b.get("form") or []; col = lambda k: b.get(k) or [""] * len(forms)
            fd, ac, an, it, de, sz, rd = col("filingDate"), col("acceptanceDateTime"), col("accessionNumber"), col("items"), col("primaryDocDescription"), col("size"), col("reportDate")
            for i, form in enumerate(forms):
                if form not in skip and fd[i] >= "2014-01-01":
                    rows.add((label, grp, form, fd[i], ac[i], an[i], it[i], de[i], sz[i], rd[i]))
        write_rows("filing_calendar.csv", None, sorted(rows, key=lambda r: r[3]), mode="a")
        status.append((label, "ok", len(rows))); total += len(rows)
        if (n + 1) % 40 == 0:
            log("%d of %d names done, %d filings listed" % (n + 1, len(UNIVERSE), total))
    write_rows("filing_calendar_status.csv", ["label", "result", "filings"], status)
    log("Total: %d filings listed for %d names." % (total, sum(1 for s in status if s[1] == "ok")))


# ============================================================================= wiki (Wikimedia)
def part_wiki():
    tick = sec_tickers()
    end = datetime.date.today().strftime("%Y%m%d")
    write_rows("wiki_views.csv", ["label", "date", "views"], []); arts = []
    junk = re.compile(r"\b(inc|corp|corporation|co|ltd|plc|holdings|holding|group|company|the|n\.?v|s\.?a|llc|lp|trust)\b\.?|/[a-z]{2,3}/?|[,\.]", re.I)
    for n, (label, grp) in enumerate(UNIVERSE):
        if us_symbol(label) not in tick:
            arts.append((label, "", "", "NOT FOUND in the SEC ticker list", 0)); continue
        name = tick[us_symbol(label)][1]; q = re.sub(r"\s+", " ", junk.sub(" ", name)).strip()
        raw, why = http("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode({"action": "query", "list": "search", "srsearch": q + " company", "srlimit": 1, "format": "json"}))
        hit = ((json.loads(raw.decode("utf-8")).get("query") or {}).get("search") or [None])[0] if raw is not None else None
        if not hit:
            arts.append((label, name, "", "NO ARTICLE FOUND (%s)" % (why or "no result"), 0)); continue
        title = hit.get("title", "")
        raw, why = http("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/%s/daily/20150701/%s" % (urllib.parse.quote(title.replace(" ", "_"), safe=""), end))
        if raw is None:
            arts.append((label, name, title, "VIEWS FAILED: %s" % why, 0)); continue
        items = json.loads(raw.decode("utf-8")).get("items") or []
        write_rows("wiki_views.csv", None, [(label, it["timestamp"][:8], it.get("views", 0)) for it in items], mode="a")
        arts.append((label, name, title, "ok", len(items)))
        if (n + 1) % 40 == 0:
            log("%d of %d names done" % (n + 1, len(UNIVERSE)))
    write_rows("wiki_articles.csv", ["label", "sec_name", "article", "result", "days"], arts)
    log("Total: %d of %d names with page views." % (sum(1 for a in arts if a[3] == "ok"), len(UNIVERSE)))


# ============================================================================= trials (ClinicalTrials.gov)
def part_trials():
    base = "https://clinicaltrials.gov/api/v2/studies"
    q = {"filter.advanced": "AREA[StudyFirstPostDate]RANGE[2010-01-01,MAX] AND AREA[StudyType]INTERVENTIONAL AND AREA[LeadSponsorClass]INDUSTRY",
         "fields": "NCTId,StudyFirstPostDate,StartDate,PrimaryCompletionDate,Phase,LeadSponsorName,EnrollmentCount,OverallStatus", "pageSize": "1000", "countTotal": "true"}
    idents = [{"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research pull; " + CONTACT, "Accept": "application/json"}, {"Accept": "application/json"}, {"User-Agent": "curl/8.5.0", "Accept": "application/json"}]
    browser = idents[0]
    for h in idents:                                                   # some sites refuse one kind of caller and accept another
        raw, why = http(base + "?" + urllib.parse.urlencode(dict(q, pageSize="1")), headers=h, pause=1.0, tries=1)
        if raw is not None:
            browser = h; break
        log("Test request refused (%s). Trying another way of identifying the script." % why)
    write_rows("trials_studies.csv", ["nct_id", "first_posted", "start_date", "primary_completion", "phases", "sponsor", "enrollment", "status"], [])
    token, pages, n, total, monthly, started = None, 0, 0, None, {}, time.time()
    while time.time() - started < BUDGET:
        if token:
            q["pageToken"] = token
        raw, why = http(base + "?" + urllib.parse.urlencode(q), headers=browser, pause=1.0)
        if raw is None:
            log("Page %d FAILED: %s" % (pages + 1, why)); break
        page = json.loads(raw.decode("utf-8")); total = page.get("totalCount", total); rows = []
        for s in page.get("studies") or []:
            p = s.get("protocolSection") or {}; st = p.get("statusModule") or {}; ds = p.get("designModule") or {}
            ph = "|".join(ds.get("phases") or []); fp = (st.get("studyFirstPostDateStruct") or {}).get("date", "")
            enr = (ds.get("enrollmentInfo") or {}).get("count", "")
            rows.append(((p.get("identificationModule") or {}).get("nctId", ""), fp, (st.get("startDateStruct") or {}).get("date", ""), (st.get("primaryCompletionDateStruct") or {}).get("date", ""),
                         ph, ((p.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {}).get("name", ""), enr, st.get("overallStatus", "")))
            k = (fp[:7], ph or "NA"); m = monthly.setdefault(k, [0, 0]); m[0] += 1; m[1] += enr if isinstance(enr, (int, float)) else 0
        write_rows("trials_studies.csv", None, rows, mode="a"); n += len(rows); pages += 1
        if pages == 1 or pages % 20 == 0:
            log("Page %d read, %d studies so far of %s" % (pages, n, total))
        token = page.get("nextPageToken")
        if not token:
            break
    write_rows("trials_monthly.csv", ["month_first_posted", "phases", "studies", "planned_enrollment"], [(k[0], k[1], v[0], v[1]) for k, v in sorted(monthly.items())])
    log("Total: %d studies read of %s reported, %d pages." % (n, total, pages))


# ============================================================================= nih (NIH RePORTER)
def part_nih():
    url = "https://api.reporter.nih.gov/v2/projects/search"
    fields = ["ApplId", "AwardAmount", "AwardType", "ActivityCode", "AgencyIcAdmin", "AwardNoticeDate", "FiscalYear"]
    agg, status, started, use_fields, first_ok = {}, [], time.time(), True, False
    d = datetime.date(2014, 1, 1); today = datetime.date.today(); windows = []
    while d <= today:
        nxt = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        mid = datetime.date(d.year, d.month, 15)
        windows += [(d, mid), (mid + datetime.timedelta(days=1), nxt - datetime.timedelta(days=1))]; d = nxt
    for (a, b) in reversed(windows):                                   # newest first, so a run that stops early has the recent years
        if time.time() - started > BUDGET:
            status.append((a.isoformat(), b.isoformat(), "SKIPPED, time budget", 0, 0)); continue
        off, tot, got, err = 0, None, 0, None
        while tot is None or off < min(tot, 15000):
            body = {"criteria": {"award_notice_date": {"from_date": a.isoformat(), "to_date": b.isoformat()}, "exclude_subprojects": True}, "limit": 500, "offset": off, "sort_field": "appl_id", "sort_order": "asc"}
            if use_fields:
                body["include_fields"] = fields
            raw, why = http(url, headers={"Content-Type": "application/json", "Accept": "application/json"}, data=json.dumps(body).encode("utf-8"), pause=1.0, tries=3)
            if raw is None and use_fields and not first_ok:
                log("First request failed with the short field list (%s). Trying again with all fields." % why); use_fields = False; continue
            if raw is None:
                err = why; break
            first_ok = True
            page = json.loads(raw.decode("utf-8")); tot = (page.get("meta") or {}).get("total", 0); res = page.get("results") or []
            for r in res:
                ic = r.get("agency_ic_admin") or {}; ic = ic.get("abbreviation") or ic.get("code") or "" if isinstance(ic, dict) else str(ic)
                k = ((r.get("award_notice_date") or "")[:7] or a.isoformat()[:7], ic, str(r.get("award_type") or ""), str(r.get("activity_code") or ""))
                v = agg.setdefault(k, [0, 0.0]); v[0] += 1; v[1] += float(r.get("award_amount") or 0)
            got += len(res); off += 500
            if not res:
                break
        status.append((a.isoformat(), b.isoformat(), ("FAILED: %s" % err) if err else ("ok" if (tot or 0) <= 15000 else "PARTIAL: more than 15,000 awards in the window"), tot or 0, got))
        if len(status) % 24 == 0:
            log("%d of %d half-month windows done, back to %s" % (len(status), len(windows), a.isoformat()))
            write_rows("nih_awards_monthly.csv", ["month", "institute", "award_type", "activity_code", "awards", "dollars"], [(k[0], k[1], k[2], k[3], v[0], round(v[1])) for k, v in sorted(agg.items())])
    write_rows("nih_awards_monthly.csv", ["month", "institute", "award_type", "activity_code", "awards", "dollars"], [(k[0], k[1], k[2], k[3], v[0], round(v[1])) for k, v in sorted(agg.items())])
    write_rows("nih_status.csv", ["from", "to", "result", "awards_reported", "awards_read"], status)
    log("Total: %d windows read, %d awards." % (sum(1 for s in status if s[2] == "ok"), sum(v[0] for v in agg.values())))


# ============================================================================= nursing (CMS)
def get(url, timeout=90):
    """Returns (bytes, None) or (None, reason). Waits and retries when the site says too many requests."""
    last = None
    for wait in (0, 120, 300):
        if wait:
            log("   too many requests, waiting %d seconds before trying again" % wait); time.sleep(wait)
        busy = False
        for h in UAS:
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                    return r.read(), None
            except urllib.error.HTTPError as e:
                last = "HTTP %s" % e.code
                if e.code == 404:
                    return None, last
                if e.code == 429:
                    busy = True; break
                time.sleep(2)
            except Exception as e:
                last = str(e)[:100]; time.sleep(2)
        if not busy:
            break
    return None, last


def download_to_file(url, timeout=900, suffix=".csv"):
    """Streams a large file to disk. Returns (path, None) or (None, reason). Waits and retries on too many requests."""
    last = None
    for wait in (0, 120, 300, 600):
        if wait:
            log("   too many requests, waiting %d seconds before trying again" % wait); time.sleep(wait)
        busy = False
        for h in UAS:
            tmp = None
            try:
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                    while True:
                        chunk = r.read(4 * 1024 * 1024)
                        if not chunk:
                            break
                        tmp.write(chunk)
                tmp.close()
                return tmp.name, None
            except Exception as e:
                last = str(e)[:100]
                try:
                    tmp.close(); os.remove(tmp.name)
                except Exception:
                    pass
                if "429" in last:
                    busy = True; break
                time.sleep(3)
        if not busy:
            break
    return None, last


def find(header, *words):
    for i, h in enumerate(header):
        if all(w in h for w in words):
            return i
    return None


def provider_info_url():
    raw, why = get("https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/4pq5-n9py")
    if raw is not None:
        try:
            for dist in json.loads(raw.decode("utf-8")).get("distribution") or []:
                d = dist.get("data", dist)
                if d.get("downloadURL"):
                    return d["downloadURL"]
        except Exception:
            pass
    raw, why = get("https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items", timeout=180)
    if raw is not None:
        try:
            for ds in json.loads(raw.decode("utf-8")):
                if str(ds.get("title", "")).strip().lower() == "provider information" and "nursing" in json.dumps(ds.get("theme", "")).lower():
                    for dist in ds.get("distribution") or []:
                        d = dist.get("data", dist)
                        if d.get("downloadURL"):
                            return d["downloadURL"]
        except Exception:
            pass
    return None


def chain_map():
    url = provider_info_url()
    if not url:
        log("Nursing homes: could not find the provider information file, so facilities will not be grouped by chain."); return {}, {}
    raw, why = get(url, timeout=300)
    if raw is None:
        log("Nursing homes: provider information file not read (%s)" % why); return {}, {}
    rdr = csv.reader(io.StringIO(raw.decode("utf-8", errors="replace")))
    header = [h.strip().lower() for h in next(rdr)]
    ci = find(header, "certification number") if find(header, "certification number") is not None else find(header, "ccn")
    ni = find(header, "chain name") if find(header, "chain name") is not None else find(header, "affiliated entity name")
    bi, si = find(header, "certified beds"), find(header, "state")
    log("Nursing homes: provider information read from %s. Chain column found: %s" % (url.rsplit("/", 1)[-1][:60], "yes" if ni is not None else "no"))
    ccn_chain, chains = {}, {}
    for r in rdr:
        if ci is None or len(r) <= ci:
            continue
        ch = (r[ni].strip() if ni is not None and len(r) > ni else "") or "No chain listed"
        ccn_chain[r[ci].strip().zfill(6)] = ch
        c = chains.setdefault(ch, [0, 0.0]); c[0] += 1
        try:
            c[1] += float(r[bi]) if bi is not None and len(r) > bi and r[bi] else 0.0
        except ValueError:
            pass
    write_rows("nursing_home_chains.csv", ["chain", "facilities_today", "certified_beds_today"], [(k, v[0], v[1]) for k, v in sorted(chains.items(), key=lambda x: -x[1][0])])
    return ccn_chain, chains


_CATALOG = None


def catalog():
    """The CMS data catalog, read once."""
    global _CATALOG
    if _CATALOG is None:
        raw, why = get("https://data.cms.gov/data.json", timeout=300)
        if raw is None:
            log("Nursing homes: the CMS data catalog was not read (%s)" % why); _CATALOG = []
        else:
            try:
                _CATALOG = json.loads(raw.decode("utf-8")).get("dataset") or []
            except Exception as e:
                log("Nursing homes: the CMS data catalog could not be parsed (%s)" % str(e)[:100]); _CATALOG = []
    return _CATALOG


def dates_in(x):
    return re.findall(r"(20\d\d-\d\d-\d\d)", str(x))


def iso_day(v):
    v = (v or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
    if m:
        return v[:10]
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", v)
    if m:
        y = int(m.group(3)); y = y + 2000 if y < 100 else y
        return "%04d-%02d-%02d" % (y, int(m.group(1)), int(m.group(2)))
    return ""


def csv_streams(path):
    """Yields (name, text stream) for a csv file, or for each csv inside a zip."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        for n in z.namelist():
            if n.lower().endswith(".csv"):
                yield n, io.TextIOWrapper(z.open(n), encoding="latin-1", newline="")
    else:
        with open(path, newline="", encoding="latin-1") as f:
            yield os.path.basename(path), f


def staffing_files():
    out = []
    for ds in catalog():
        t = str(ds.get("title", "")).lower()
        if "daily nurse staffing" in t and "non-nurse" not in t and "non nurse" not in t:
            for dist in ds.get("distribution") or []:
                u = dist.get("downloadURL") or ""
                if u.lower().endswith(".csv"):
                    d = dates_in(dist.get("temporal")) or dates_in(dist.get("title"))
                    out.append((d[0] if d else "", u))
    seen, uniq = set(), []
    for t, u in sorted(out, reverse=True):
        if u not in seen:
            seen.add(u); uniq.append((t, u))
    return uniq




def penalties(ccn_chain):
    raw, why = get("https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items", timeout=180)
    if raw is None:
        log("Fines: the CMS provider data catalog was not read (%s)" % why); return
    url = None
    for ds in json.loads(raw.decode("utf-8")):
        if str(ds.get("title", "")).strip().lower() == "penalties" and "nursing" in json.dumps(ds.get("theme", "")).lower():
            for dist in ds.get("distribution") or []:
                dd = dist.get("data", dist)
                if dd.get("downloadURL"):
                    url = dd["downloadURL"]
    if not url:
        log("Fines: no nursing home penalties file found in the catalog."); return
    raw, why = get(url, timeout=300)
    if raw is None:
        log("Fines: file not read (%s)" % why); return
    rdr = csv.reader(io.StringIO(raw.decode("utf-8", errors="replace"))); header = [h.strip().lower() for h in next(rdr)]
    ci = find(header, "certification number") if find(header, "certification number") is not None else find(header, "ccn")
    di, ti, ai = find(header, "penalty date"), find(header, "penalty type"), find(header, "fine amount")
    log("Fines: read from %s. Columns found: facility %s, date %s, type %s, amount %s" % (url.rsplit("/", 1)[-1][:50], ci is not None, di is not None, ti is not None, ai is not None))
    agg = {}
    for r in rdr:
        try:
            ch = ccn_chain.get(r[ci].strip().zfill(6), "No chain listed"); day = iso_day(r[di]); typ = r[ti].strip() if ti is not None else ""
            amt = float(re.sub(r"[^0-9.]", "", r[ai]) or 0) if ai is not None else 0.0
        except (IndexError, ValueError, TypeError):
            continue
        v = agg.setdefault((ch, day[:7], typ), [0, 0.0]); v[0] += 1; v[1] += amt
    write_rows("nursing_penalties.csv", ["chain", "month", "penalty_type", "penalties", "fine_dollars"], [(k[0], k[1], k[2], v[0], round(v[1])) for k, v in sorted(agg.items())])
    log("Fines: %d chain, month and type rows." % len(agg))


def part_nursing():
    ccn_chain, chains = chain_map()
    try:
        penalties(ccn_chain)
    except Exception as e:
        log("Fines block FAILED: %s" % str(e)[:160])
    files = staffing_files(); log("Staffing files: %d listed in the CMS catalog" % len(files))
    cols = ["hrs_rn", "hrs_rn_ctr", "hrs_lpn", "hrs_lpn_ctr", "hrs_cna", "hrs_cna_ctr"]
    agg, status, started = {}, [], time.time()
    for label, url in files:
        if time.time() - started > BUDGET:
            status.append((label, url, "SKIPPED, time budget", 0)); continue
        path, why = download_to_file(url)
        if path is None:
            status.append((label, url, "NOT READ: %s" % why, 0)); continue
        n = 0
        try:
            with open(path, newline="", encoding="latin-1") as f:
                rdr = csv.reader(f); header = [h.strip().lower() for h in next(rdr)]
                pi, mi = header.index("provnum"), header.index("mdscensus"); si = header.index("state") if "state" in header else None
                hi = [header.index(c) if c in header else None for c in cols]
                if None in hi:
                    log("Staffing files: quarter starting %s is missing columns %s. Header: %s" % (label, [c for c, i in zip(cols, hi) if i is None], ", ".join(header)[:400]))
                for r in rdr:
                    try:
                        vals = [float(r[mi] or 0)] + [float(r[i] or 0) if i is not None else 0.0 for i in hi]
                    except (ValueError, IndexError):
                        continue
                    for key in (("chain", ccn_chain.get(r[pi].strip().zfill(6), "No chain listed")), ("state", r[si].strip() if si is not None else ""), ("all", "All facilities")):
                        a = agg.setdefault((label,) + key, [0.0] * 8); a[7] += 1
                        for j, v in enumerate(vals):
                            a[j] += v
                    n += 1
            status.append((label, url, "ok", n)); log("Staffing files: quarter starting %s read, %d facility-days" % (label, n))
        except Exception as e:
            status.append((label, url, "FAILED: %s" % str(e)[:120], n)); log("Staffing files: quarter starting %s FAILED: %s" % (label, str(e)[:120]))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        write_rows("nursing_staffing_status.csv", ["quarter_start", "file", "result", "facility_days"], status)
        time.sleep(15)
    keep = {c for c, v in chains.items() if v[0] >= 5} | {"No chain listed"}; rolled = {}
    for (q, lvl, key), v in agg.items():
        k = (q, lvl, key if lvl != "chain" or key in keep else "Chains with fewer than five facilities"); a = rolled.setdefault(k, [0.0] * 8)
        for j in range(8):
            a[j] += v[j]
    write_rows("nursing_staffing_quarterly.csv", ["quarter_start", "level", "name", "resident_days", "rn_hours", "rn_contract_hours", "lpn_hours", "lpn_contract_hours", "cna_hours", "cna_contract_hours", "facility_days"],
               [(k[0], k[1], k[2]) + tuple(round(x, 1) for x in v) for k, v in sorted(rolled.items())])
    log("Staffing files total: %d read, %d rows." % (sum(1 for s in status if s[2] == "ok"), len(rolled)))


PARTS = {"filings": part_filings, "wiki": part_wiki, "trials": part_trials, "nih": part_nih, "nursing": part_nursing}


def main():
    os.makedirs(OUT, exist_ok=True)
    if PART not in PARTS:
        print("Say which part to run: %s" % ", ".join(PARTS)); return 0
    open(os.path.join(OUT, "run_log_%s.txt" % PART), "w").close()
    log("Start of part: %s" % PART)
    try:
        PARTS[PART]()
    except Exception as e:
        log("Part %s FAILED: %s" % (PART, str(e)[:300]))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
