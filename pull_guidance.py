#!/usr/bin/env python3
"""
Guidance pull for the healthcare services return drivers study. Version 1.

Source: SEC EDGAR only. Public filings, no keys.
  1. Every 8-K since 1/1/2015 for each US filer in the universe, with its item codes
     (results, executive changes, impairments, acquisitions and so on).
  2. For each results 8-K (Item 2.02), the earnings press release attached as Exhibit 99.1.
     The script reads the release and keeps the headline, the sentences that talk about
     guidance or outlook, and the lines of any guidance table.

Nothing is downloaded by hand. Newest filings are read first, so a run that is cut short
still has the recent years complete.

Outputs (folder "output"):
  edgar_8k_all_items.csv    one row per 8-K, any item
  guidance_extracts.csv     the headline, guidance sentences and guidance table lines from each release
  guidance_status.csv       one row per results filing: which exhibit was read and how much was found
  run_log.txt
"""
import csv, html, json, os, re, sys, time, datetime, urllib.request, urllib.error

START = "2015-01-01"
OUT = "output"
BUDGET = 150 * 60            # seconds allowed for reading the releases
PAUSE = 0.13                 # seconds between SEC requests, well inside the SEC limit of 10 a second
MAX_BYTES = 5 * 1024 * 1024
T0 = time.time()
# The SEC asks automated tools to identify themselves with a contact address. Change this line to use a different one.
SEC_CONTACT = "Parkman Healthcare Partners research jtrunz@parkmanhp.com"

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
        with open(os.path.join(OUT, "run_log.txt"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def write_csv(name, header, rows, mode="w"):
    with open(os.path.join(OUT, name), mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if header:
            w.writerow(header)
        w.writerows(rows)


def sec_get(url, tries=4):
    """Returns the page as text. Backs off when the SEC asks us to slow down."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": SEC_CONTACT})
            with urllib.request.urlopen(req, timeout=45) as r:
                raw = r.read(MAX_BYTES)
            time.sleep(PAUSE)
            try:
                return raw.decode("utf-8")
            except UnicodeDecodeError:
                return raw.decode("latin-1", errors="replace")
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code == 404:
                break
            time.sleep(45 * (i + 1) if e.code in (403, 429) else 3 * (i + 1))
        except Exception as e:
            last = str(e)[:100]; time.sleep(3 * (i + 1))
    raise RuntimeError(last)


def us_symbol(label):
    return label.split()[0].replace("/", "-").upper()


# ----------------------------------------------------------------------------- 1. every 8-K
def eight_ks(block, label, sym, grp, cik):
    out = []
    forms = block.get("form") or []
    def col(k, i):
        v = block.get(k) or []
        return v[i] if i < len(v) else ""
    for i, form in enumerate(forms):
        if form not in ("8-K", "8-K/A"):
            continue
        d = col("filingDate", i)
        if d < START:
            continue
        out.append((label, sym, grp, cik, d, col("acceptanceDateTime", i), form, col("items", i) or "", col("accessionNumber", i), col("primaryDocument", i)))
    return out


def pull_8ks():
    tick = json.loads(sec_get("https://www.sec.gov/files/company_tickers.json"))
    cik_of = {str(v.get("ticker", "")).upper(): int(v.get("cik_str")) for v in tick.values()}
    log("SEC ticker list: %d tickers" % len(cik_of))
    rows, missing = [], []
    for n, (label, grp) in enumerate(UNIVERSE):
        sym = us_symbol(label); cik = cik_of.get(sym)
        if cik is None:
            missing.append(label); continue
        try:
            sub = json.loads(sec_get("https://data.sec.gov/submissions/CIK%010d.json" % cik))
            found = eight_ks((sub.get("filings") or {}).get("recent") or {}, label, sym, grp, cik)
            for extra in (sub.get("filings") or {}).get("files") or []:
                if (extra.get("filingTo") or "9999") < START:
                    continue
                found += eight_ks(json.loads(sec_get("https://data.sec.gov/submissions/%s" % extra.get("name"))), label, sym, grp, cik)
            rows += sorted(set(found))
        except Exception as e:
            log("8-K list for %s FAILED: %s" % (label, str(e)[:100]))
        if (n + 1) % 50 == 0:
            log("8-K lists: %d of %d names done, %d filings so far" % (n + 1, len(UNIVERSE), len(rows)))
    write_csv("edgar_8k_all_items.csv", ["label", "sec_symbol", "group", "cik", "filing_date", "accepted_datetime", "form", "items", "accession", "primary_document"], rows)
    log("8-K total: %d filings for %d names. Not in the SEC ticker list: %s" % (len(rows), len({r[0] for r in rows}), ", ".join(missing) or "none"))
    return rows


# ----------------------------------------------------------------------------- 2. the earnings releases
ROW = re.compile(r'<a[^>]+href="(/Archives/edgar/data/[^"]+)"[^>]*>[^<]*</a>\s*</td>\s*<td[^>]*>\s*(EX-99[^<\s]*)\s*</td>', re.I)
BLOCK = re.compile(r"(?i)</(p|div|tr|li|h[1-6]|table)>|<br\s*/?>")
G = re.compile(r"\b(guidance|outlook)\b", re.I)
F = re.compile(r"\b(expect\w*|anticipat\w*|project\w*|forecast\w*|target\w*)\b", re.I)
Y = re.compile(r"(full[- ]year|fiscal|20[12]\d|year[- ]end|for the year)", re.I)
BOILER = re.compile(r"forward-looking|undue reliance|risks and uncertainties|safe harbor|no obligation to update|private securities litigation", re.I)
SPLIT = re.compile(r"(?<=[a-z0-9\)%\]])\.\s+(?=[A-Z\[\(])")


def find_exhibit(index_html):
    hits = ROW.findall(index_html)
    hits = [(t.upper(), h) for h, t in hits if not h.lower().endswith((".pdf", ".jpg", ".gif", ".png", ".xml", ".zip"))]
    for t, h in hits:
        if t.startswith("EX-99.1") or t == "EX-99.01":
            return t, h
    return hits[0] if hits else (None, None)


def to_lines(doc):
    t = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", doc)
    t = re.sub(r"(?i)</t[dh]>", " | ", t)
    t = BLOCK.sub("\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    out = []
    for line in t.split("\n"):
        line = re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"[ \t\r\f\v]+", " ", line)).strip(" |")
        if line:
            out.append(line)
    return out


def extract(doc):
    """Headline, guidance sentences and guidance table lines from one press release."""
    lines = to_lines(doc)
    if not lines:
        return [], 0
    out = [("headline", 1, 0.0, " / ".join(lines[:4])[:420])]
    total = sum(len(l) for l in lines) or 1; pos = 0; k = 0; seen = set()
    for line in lines:                                   # sentences are split inside each paragraph, never across them
        start = pos; pos += len(line) + 1
        if k >= 12 or line.count("|") >= 2:
            continue
        for s in SPLIT.split(line):
            if len(s) < 30 or BOILER.search(s):
                continue
            if G.search(s) or (F.search(s) and Y.search(s)):
                t = s.strip()[:320]
                if t in seen:
                    continue
                seen.add(t); k += 1; out.append(("sentence", k, round(start / total, 4), t))
                if k >= 12:
                    break
    k = 0
    for i, line in enumerate(lines):                     # figures that sit under a short guidance or outlook heading
        if i < 3 or k >= 12 or len(line) >= 100 or not G.search(line):
            continue
        for nxt in lines[i + 1:i + 26]:
            if len(nxt) < 240 and re.search(r"\d", nxt) and ("|" in nxt or "$" in nxt or "%" in nxt) and not BOILER.search(nxt):
                t = (line[:80] + " >> " + nxt)[:320]
                if t in seen:
                    continue
                seen.add(t); k += 1; out.append(("table line", k, round(i / len(lines), 4), t))
                if k >= 12:
                    break
    return out, total


def pull_releases(all_rows):
    results = [r for r in all_rows if "2.02" in [x.strip() for x in r[7].split(",")]]
    results.sort(key=lambda r: r[4], reverse=True)                      # newest first
    log("Results filings to read: %d" % len(results))
    write_csv("guidance_extracts.csv", ["label", "filing_date", "accession", "exhibit", "kind", "order", "position", "text"], [])
    hdr = ["label", "group", "filing_date", "accepted_datetime", "accession", "result", "exhibit", "exhibit_url", "characters", "extracts", "mentions_guidance"]
    status, buf, started, done, streak = [], [], time.time(), 0, 0
    for n, r in enumerate(results):
        label, sym, grp, cik, fdate, acc_dt, form, items, acc, prim = r
        if time.time() - started > BUDGET:
            status.append((label, grp, fdate, acc_dt, acc, "SKIPPED, time budget", "", "", 0, 0, "")); continue
        if streak >= 25:
            status.append((label, grp, fdate, acc_dt, acc, "SKIPPED after repeated failures", "", "", 0, 0, "")); continue
        base = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (cik, acc.replace("-", ""))
        try:
            ex_type, href = find_exhibit(sec_get(base + acc + "-index.htm"))
            if not href:
                status.append((label, grp, fdate, acc_dt, acc, "No Exhibit 99 found", "", "", 0, 0, "")); streak = 0; continue
            url = "https://www.sec.gov" + href
            ex, chars = extract(sec_get(url))
            buf += [(label, fdate, acc, ex_type, kind, k, p, t) for kind, k, p, t in ex]
            status.append((label, grp, fdate, acc_dt, acc, "ok", ex_type, url, chars, len(ex), "Yes" if any(kind != "headline" for kind, _, _, _ in ex) else ""))
            done += 1; streak = 0
        except Exception as e:
            streak += 1
            status.append((label, grp, fdate, acc_dt, acc, "FAILED: %s" % str(e)[:100], "", "", 0, 0, ""))
        if (n + 1) % 100 == 0:
            write_csv("guidance_extracts.csv", None, buf, mode="a"); buf = []
            write_csv("guidance_status.csv", hdr, status)
            log("Releases: %d of %d filings handled, %d read, back to %s" % (n + 1, len(results), done, fdate))
    write_csv("guidance_extracts.csv", None, buf, mode="a")
    write_csv("guidance_status.csv", hdr, status)
    log("Releases total: %d of %d read" % (done, len(results)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d US names, from %s." % (len(UNIVERSE), START))
    try:
        rows = pull_8ks()
    except Exception as e:
        log("8-K block FAILED: %s" % e); rows = []
    try:
        if rows:
            pull_releases(rows)
    except Exception as e:
        log("Release block FAILED: %s" % e)
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
