#!/usr/bin/env python3
"""
Sector KPI pull for the healthcare services return drivers study. Version 1.

Source: SEC EDGAR only. Public filings, no keys.
For each results 8-K since 1/1/2015, the script reads the earnings press release (Exhibit 99.1) and keeps
the lines that report the operating metrics that matter for that name's sector: MLR and membership for
payors, admissions and revenue per admission for hospitals, occupancy and skilled mix for post acute,
treatments for dialysis, bookings and backlog for CROs, and so on. Each line is saved with the nearest
period heading above it, so the columns of a table can be read.

To halve the run time: put the file guidance_status.csv from the guidance pull in the top folder of the
repository before running. The script then already knows where each release is.

Outputs (folder "output"):
  kpi_extracts.csv    one row per KPI line: name, group, filing date, KPI family, period heading, text
  kpi_status.csv      one row per results filing
  run_log.txt
"""
import csv, html, json, os, re, sys, time, datetime, urllib.request, urllib.error

START = "2015-01-01"
OUT = "output"
BUDGET = 160 * 60
PAUSE = 0.13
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



# ----------------------------------------------------------------------------- KPI families and which sectors use them
FAM = {
    "mlr": r"(medical (loss|care|benefit|costs?) ratio|benefits? expense ratio|medical benefit ratio|health benefits ratio|\bMLR\b|\bMCR\b|\bMBR\b|\bBER\b|\bHBR\b)",
    "membership": r"(membership|\bmembers\b|\blives\b|enrollment)",
    "claims payable": r"days (in )?claims payable",
    "cost ratio": r"(operating (cost|expense) ratio|SG&A (expense )?ratio|administrative (expense|cost) ratio|adjusted SG&A)",
    "admissions": r"(admissions|discharges)",
    "surgeries and visits": r"(surger(y|ies)|emergency room visits|ER visits|outpatient visits|patient visits|visits per day|total visits|visit volumes?)",
    "revenue per unit": r"revenue per (equivalent |adjusted |same[- ]facility )?(admission|visit|treatment|patient day|discharge|requisition|hour|case|procedure|scan|episode|member|unit)",
    "occupancy and census": r"(occupancy|average daily census|\bADC\b|skilled (nursing )?mix|patient days|length of stay)",
    "hours and treatments": r"(hours of care|\bPDN\b|patient hours|billable hours|treatments|normalized non-acquired)",
    "same store": r"same[- ](store|facility|facilities|center|centre|unit|property|hospital|practice|clinic)",
    "organic growth": r"(organic|core)( revenue| sales)? (growth|increase|decline)",
    "bookings and backlog": r"(net new business|bookings|book[- ]to[- ]bill|backlog|remaining performance obligations|\bRPO\b|net (business )?awards|cancellations)",
    "recurring revenue": r"(annual(ized)? recurring revenue|\bARR\b|net (revenue|dollar) retention|subscription revenue|recurring revenue)",
    "volumes": r"((requisition|procedure|scan|case|script|prescription|claims|test|shipment)s? volumes?|volumes? (increased|decreased|grew|growth|declined))",
    "scripts": r"(prescriptions (filled|dispensed)|adjusted (scripts|claims|prescriptions)|generic dispensing|same[- ]store (pharmacy|prescription))",
    "real estate": r"(same[- ](store|property) (cash )?NOI|\bSSNOI\b|funds from operations|\bFFO\b|\bAFFO\b|EBITDARM? coverage)",
    "labor": r"(contract labor|salaries(, wages)? and benefits|premium (labor|pay)|turnover|clinicians|travelers on assignment|bill rates?|agency (labor|staffing))",
    "margins": r"(adjusted EBITDA margin|operating margin|gross margin|center margin|medical margin|segment margin)",
    "payor mix": r"(payor mix|payer mix|commercial mix|medicare advantage mix)",
    "customers": r"(active customers|net sales per active customer|approved members|client retention)",
}
RX = {k: re.compile(v, re.I) for k, v in FAM.items()}
GROUP_FAM = {
    "LEGACY PAYOR": ["mlr", "membership", "claims payable", "cost ratio", "margins"],
    "EMERGING PAYOR": ["mlr", "membership", "claims payable", "cost ratio", "margins"],
    "EMERGING RISK PROVIDER": ["mlr", "membership", "margins", "revenue per unit", "same store"],
    "HOSPITALS": ["admissions", "surgeries and visits", "revenue per unit", "same store", "labor", "payor mix", "margins"],
    "HEALTH/BEHAVIORAL SERVICES": ["admissions", "occupancy and census", "revenue per unit", "same store", "surgeries and visits", "labor", "margins"],
    "DIALYSIS": ["hours and treatments", "revenue per unit", "labor", "margins"],
    "PHYSICIAN/FACILITY MANAGEMENT/STAFFING": ["same store", "surgeries and visits", "volumes", "revenue per unit", "labor", "margins"],
    "POST ACUTE": ["occupancy and census", "admissions", "revenue per unit", "same store", "labor", "payor mix", "margins"],
    "HOME HEALTH": ["admissions", "occupancy and census", "hours and treatments", "revenue per unit", "same store", "labor", "margins"],
    "DRUG RETAIL & PHARMACY SERVICES": ["scripts", "same store", "volumes", "organic growth", "margins"],
    "DISTRIBUTORS": ["organic growth", "volumes", "scripts", "margins"],
    "HCIT": ["recurring revenue", "bookings and backlog", "customers", "organic growth", "margins"],
    "CROs/PHARMA SERVICES": ["bookings and backlog", "organic growth", "volumes", "margins"],
    "CMOs/PHARMA SERVICES": ["bookings and backlog", "organic growth", "volumes", "margins"],
    "DIAGNOSTIC SERVICES": ["volumes", "revenue per unit", "organic growth", "margins"],
    "LST Trunz #2": ["organic growth", "bookings and backlog", "recurring revenue", "margins"],
    "DENTAL": ["organic growth", "same store", "volumes", "customers", "margins"],
    "VET": ["organic growth", "same store", "volumes", "customers", "margins"],
    "HEALTHCARE REITs": ["real estate", "occupancy and census", "same store"],
    "PRIVATE EXCHANGES": ["membership", "customers", "margins"],
}
DEFAULT_FAM = ["organic growth", "same store", "volumes", "revenue per unit", "labor", "margins", "surgeries and visits"]
PER_FAMILY, PER_RELEASE = 4, 30

ROW = re.compile(r'<a[^>]+href="(/Archives/edgar/data/[^"]+)"[^>]*>[^<]*</a>\s*</td>\s*<td[^>]*>\s*(EX-99[^<\s]*)\s*</td>', re.I)
BLOCK = re.compile(r"(?i)</(p|div|tr|li|h[1-6]|table)>|<br\s*/?>")
BOILER = re.compile(r"forward-looking|undue reliance|risks and uncertainties|safe harbor|no obligation to update|private securities litigation", re.I)
SPLIT = re.compile(r"(?<=[a-z0-9\)%\]])\.\s+(?=[A-Z\[\(])")
HEAD = re.compile(r"(months|quarters?|years?|weeks) ended|(three|six|nine|twelve) months|\b20[12]\d\b.*\|.*\b20[12]\d\b", re.I)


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


def extract(doc, group):
    """KPI lines for this sector, each with the nearest period heading above it."""
    lines = to_lines(doc)
    fams = GROUP_FAM.get(group, DEFAULT_FAM)
    count = {f: 0 for f in fams}; out = []; seen = set(); heads = []
    for i, line in enumerate(lines):
        if len(line) < 170 and HEAD.search(line):
            heads = [h for h in heads if i - h[0] <= 3][-1:] + [(i, line[:110])]
        if len(out) >= PER_RELEASE:
            break
        if BOILER.search(line) or not re.search(r"\d", line):
            continue
        pieces = [line] if line.count("|") >= 2 else SPLIT.split(line)       # table rows stay whole, prose is split into sentences
        for piece in pieces:
            if not re.search(r"\d", piece) or len(piece) < 12:
                continue
            for f in fams:
                if count[f] < PER_FAMILY and RX[f].search(piece):
                    t = piece.strip()[:300]
                    if (f, t) in seen:
                        continue
                    seen.add((f, t)); count[f] += 1
                    head = " / ".join(h[1] for h in heads) if (heads and i - heads[-1][0] <= 25) else ""
                    out.append((f, count[f], head[:200], t))
                    break
    return out, sum(len(l) for l in lines)


def filings_from_status():
    """Uses the list of releases from the guidance pull if it has been added to the repository."""
    for name in ("guidance_status.csv", os.path.join("data", "guidance_status.csv")):
        if os.path.exists(name):
            rows = []
            with open(name, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r.get("result") == "ok" and r.get("exhibit_url"):
                        rows.append((r["label"], r.get("group", ""), r["filing_date"], r["accession"], r["exhibit_url"]))
            log("Using %s: %d releases already located." % (name, len(rows)))
            return rows
    return None


def filings_from_sec():
    tick = json.loads(sec_get("https://www.sec.gov/files/company_tickers.json"))
    cik_of = {str(v.get("ticker", "")).upper(): int(v.get("cik_str")) for v in tick.values()}
    found = []
    for n, (label, grp) in enumerate(UNIVERSE):
        cik = cik_of.get(us_symbol(label))
        if cik is None:
            continue
        try:
            sub = json.loads(sec_get("https://data.sec.gov/submissions/CIK%010d.json" % cik))
            blocks = [(sub.get("filings") or {}).get("recent") or {}]
            for extra in (sub.get("filings") or {}).get("files") or []:
                if (extra.get("filingTo") or "9999") >= START:
                    blocks.append(json.loads(sec_get("https://data.sec.gov/submissions/%s" % extra.get("name"))))
            for b in blocks:
                forms = b.get("form") or []
                for i, form in enumerate(forms):
                    items = ((b.get("items") or [""] * len(forms))[i] or "")
                    d = (b.get("filingDate") or [""] * len(forms))[i]
                    if form in ("8-K", "8-K/A") and d >= START and "2.02" in [x.strip() for x in items.split(",")]:
                        found.append((label, grp, d, (b.get("accessionNumber") or [""] * len(forms))[i], cik))
        except Exception as e:
            log("Filing list for %s FAILED: %s" % (label, str(e)[:100]))
        if (n + 1) % 50 == 0:
            log("Filing lists: %d of %d names done, %d results filings so far" % (n + 1, len(UNIVERSE), len(found)))
    return sorted(set(found))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d US names, from %s." % (len(UNIVERSE), START))
    known = filings_from_status()
    todo = [(l, g, d, a, None, u) for l, g, d, a, u in known] if known else [(l, g, d, a, c, None) for l, g, d, a, c in filings_from_sec()]
    group_of = dict(UNIVERSE)
    todo.sort(key=lambda r: r[2], reverse=True)
    log("Releases to read: %d" % len(todo))
    write_csv("kpi_extracts.csv", ["label", "group", "filing_date", "accession", "family", "order", "period_heading", "text"], [])
    hdr = ["label", "group", "filing_date", "accession", "result", "exhibit_url", "characters", "kpi_lines"]
    status, buf, started, done, streak = [], [], time.time(), 0, 0
    for n, (label, grp, fdate, acc, cik, url) in enumerate(todo):
        grp = grp or group_of.get(label, "")
        if time.time() - started > BUDGET:
            status.append((label, grp, fdate, acc, "SKIPPED, time budget", "", 0, 0)); continue
        if streak >= 25:
            status.append((label, grp, fdate, acc, "SKIPPED after repeated failures", "", 0, 0)); continue
        try:
            if not url:
                base = "https://www.sec.gov/Archives/edgar/data/%d/%s/" % (cik, acc.replace("-", ""))
                ex_type, href = find_exhibit(sec_get(base + acc + "-index.htm"))
                if not href:
                    status.append((label, grp, fdate, acc, "No Exhibit 99 found", "", 0, 0)); streak = 0; continue
                url = "https://www.sec.gov" + href
            ex, chars = extract(sec_get(url), grp)
            buf += [(label, grp, fdate, acc, f, k, h, t) for f, k, h, t in ex]
            status.append((label, grp, fdate, acc, "ok", url, chars, len(ex))); done += 1; streak = 0
        except Exception as e:
            streak += 1
            status.append((label, grp, fdate, acc, "FAILED: %s" % str(e)[:100], url or "", 0, 0))
        if (n + 1) % 100 == 0:
            write_csv("kpi_extracts.csv", None, buf, mode="a"); buf = []
            write_csv("kpi_status.csv", hdr, status)
            log("Releases: %d of %d handled, %d read, back to %s" % (n + 1, len(todo), done, fdate))
    write_csv("kpi_extracts.csv", None, buf, mode="a")
    write_csv("kpi_status.csv", hdr, status)
    log("Releases total: %d of %d read" % (done, len(todo)))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
