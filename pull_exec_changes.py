#!/usr/bin/env python3
"""
Executive change pull for the healthcare services return drivers study. Version 1.

Source: SEC EDGAR only. Public filings, no keys.
For every 8-K with Item 5.02 (departure or appointment of directors and officers) each US name has filed
since 2015, the script reads the filing and records who it concerns and what happened: a departure or an
appointment, which role (chief executive, chief financial officer and so on), and wording such as interim,
effective immediately, retirement, or no disagreement. It also keeps the opening of the Item 5.02 text so
each row can be read.

Outputs (folder "output"):
  executive_changes.csv     one row per Item 5.02 filing
  executive_status.csv      one row per filing attempted
  run_log.txt
"""
import csv, gzip, html, json, os, re, sys, time, datetime, urllib.request, urllib.error

OUT = "output"
T0 = time.time()
START = "2015-01-01"
BUDGET = 240 * 60
PAUSE = 0.13
MAX_BYTES = 12 * 1024 * 1024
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


def write_rows(name, header, rows, mode="w"):
    with open(os.path.join(OUT, name), mode, newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if header:
            w.writerow(header)
        w.writerows(rows)


def sec_get(url, tries=4, timeout=180):
    """Returns (bytes, None) or (None, reason). Backs off when the SEC asks us to slow down."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": SEC_CONTACT, "Accept-Encoding": "gzip"})      # compressed transfer is lighter for the SEC and faster for us
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read(MAX_BYTES + 1)
                hd = getattr(r, "headers", None)
                if hd is not None and (hd.get("Content-Encoding") or "").lower() == "gzip":
                    raw = gzip.decompress(raw)
            time.sleep(PAUSE)
            if len(raw) > MAX_BYTES:
                return None, "larger than %d MB" % (MAX_BYTES // 1024 // 1024)
            return raw, None
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code == 404:
                return None, last
            time.sleep(45 * (i + 1) if e.code in (403, 429) else 3 * (i + 1))
        except Exception as e:
            last = str(e)[:100]; time.sleep(3 * (i + 1))
    return None, last


def us_symbol(label):
    return label.split()[0].replace("/", "-").upper()



ROLES = [
    ("ceo", r"chief executive officer|\bceo\b"),
    ("cfo", r"chief financial officer|\bcfo\b|principal financial officer"),
    ("coo", r"chief operating officer|\bcoo\b"),
    ("cao", r"chief accounting officer|principal accounting officer|controller"),
    ("president", r"(?<!vice )\bpresident\b"),
    ("legal", r"general counsel|chief legal officer"),
    ("medical", r"chief medical officer|chief clinical officer"),
    ("other_officer", r"chief [a-z]+ officer|executive vice president|senior vice president"),
    ("chair", r"\bchair(man|woman|person)?\b of the board|board chair|executive chair"),
    ("director", r"\bdirector\b|board of directors"),
]
LEAVE = re.compile(r"resign|retir|step(ping|ped|s)? down|terminat|depart|separation|will not stand for re-?election|not (to )?stand for re-?election|removed|cease[sd]? to serve|no longer serve|transition(ed|ing)? (out|from)|leave the company|leaving the company", re.I)
JOIN = re.compile(r"appoint|elected|named|promot|hired|join(ed|s|ing)? the company|will join|succeed|assume[sd]? the (role|position|responsibilit)", re.I)
MARKS = {
    "interim": r"\binterim\b|\bacting\b",
    "immediate": r"effective immediately|with immediate effect|effective as of the date",
    "retirement": r"\bretir",
    "no_disagreement": r"not (the|a) result of any disagreement|no disagreement",
    "for_cause": r"for cause|without cause",
    "health_or_personal": r"health reasons|personal reasons|family reasons",
    "other_opportunity": r"pursue other|another opportunity|other opportunities|accept(ed)? a position",
    "search": r"search for (a|his|her|their) (successor|replacement)|commenced a search|executive search",
    "pay_only": r"bonus|equity award|incentive plan|compensation committee approved|employment agreement|severance plan|retention",
}
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\(\"\u201c])")


def to_text(raw):
    t = raw.decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<ix:header.*?</ix:header>", " ", t)
    t = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", t)
    t = re.sub(r"(?i)</(p|div|tr|li|h[1-6]|table|td)>|<br\s*/?>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)


def item_502(text):
    low = text.lower(); best = ""
    for m in re.finditer(r"item\s*5\.02", low):
        e = re.search(r"item\s*\d\.\d\d|signature", low[m.end() + 40:])
        s = text[m.start():(m.end() + 40 + e.start()) if e else m.end() + 12000]
        if len(s) > len(best):
            best = s
    return best[:15000]


def classify(sec):
    """Which roles left and which roles arrived, read sentence by sentence."""
    out = {"leave_" + r: 0 for r, _ in ROLES}; out.update({"join_" + r: 0 for r, _ in ROLES})
    for s in SENT.split(sec):
        lo = s.lower(); lv, jn = bool(LEAVE.search(lo)), bool(JOIN.search(lo))
        if not (lv or jn):
            continue
        for r, pat in ROLES:
            if re.search(pat, lo):
                if lv:
                    out["leave_" + r] = 1
                if jn:
                    out["join_" + r] = 1
    low = sec.lower()
    for k, pat in MARKS.items():
        out[k] = 1 if re.search(pat, low) else 0
    return out


def filings_for(cik):
    sub, why = sec_get("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if sub is None:
        return None, why
    sub = json.loads(sub.decode("utf-8")); blocks = [(sub.get("filings") or {}).get("recent") or {}]
    for extra in (sub.get("filings") or {}).get("files") or []:
        if (extra.get("filingTo") or "9999") >= START:
            raw, why = sec_get("https://data.sec.gov/submissions/%s" % extra.get("name"))
            if raw is not None:
                blocks.append(json.loads(raw.decode("utf-8")))
    out = []
    for b in blocks:
        forms = b.get("form") or []
        for i, form in enumerate(forms):
            d = (b.get("filingDate") or [""] * len(forms))[i]; items = ((b.get("items") or [""] * len(forms))[i] or "")
            if form in ("8-K", "8-K/A") and d >= START and "5.02" in [x.strip() for x in items.split(",")]:
                out.append((form, d, (b.get("acceptanceDateTime") or [""] * len(forms))[i], (b.get("accessionNumber") or [""] * len(forms))[i], (b.get("primaryDocument") or [""] * len(forms))[i], items))
    return sorted(set(out), key=lambda r: r[1]), None


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d US names, Item 5.02 filings from %s." % (len(UNIVERSE), START))
    raw, why = sec_get("https://www.sec.gov/files/company_tickers.json")
    if raw is None:
        log("SEC ticker list FAILED: %s" % why); return 0
    cik_of = {str(v.get("ticker", "")).upper(): int(v.get("cik_str")) for v in json.loads(raw.decode("utf-8")).values()}
    keys = ["leave_" + r for r, _ in ROLES] + ["join_" + r for r, _ in ROLES] + list(MARKS)
    hdr = ["label", "group", "form", "filing_date", "accepted", "accession", "items", "section_characters"] + keys + ["opening_text"]
    write_rows("executive_changes.csv", hdr, [])
    sh = ["label", "form", "filing_date", "accession", "result"]
    status, done, total, started = [], 0, 0, time.time()
    for n, (label, grp) in enumerate(UNIVERSE):
        cik = cik_of.get(us_symbol(label))
        if cik is None:
            status.append((label, "", "", "", "NOT FOUND in the SEC ticker list")); continue
        fl, why = filings_for(cik)
        if fl is None:
            status.append((label, "", "", "", "FILING LIST FAILED: %s" % why)); continue
        total += len(fl); rows = []
        for (form, fdate, acc_time, acc, doc, items) in fl:
            if time.time() - started > BUDGET:
                status.append((label, form, fdate, acc, "SKIPPED, time budget")); continue
            if not doc:
                status.append((label, form, fdate, acc, "NO MAIN DOCUMENT LISTED")); continue
            raw, why = sec_get("https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-", ""), doc))
            if raw is None:
                status.append((label, form, fdate, acc, "NOT READ: %s" % why)); continue
            try:
                sec = item_502(to_text(raw))
                if not sec:
                    status.append((label, form, fdate, acc, "ITEM 5.02 TEXT NOT FOUND")); continue
                c = classify(sec)
                rows.append([label, grp, form, fdate, acc_time, acc, items, len(sec)] + [c[k] for k in keys] + [sec[:700]])
                status.append((label, form, fdate, acc, "ok")); done += 1
            except Exception as e:
                status.append((label, form, fdate, acc, "FAILED: %s" % str(e)[:100]))
        write_rows("executive_changes.csv", None, rows, mode="a")
        if (n + 1) % 20 == 0:
            write_rows("executive_status.csv", sh, status)
            log("%d of %d names done, %d filings read" % (n + 1, len(UNIVERSE), done))
    write_rows("executive_status.csv", sh, status)
    log("Total: %d of %d Item 5.02 filings read." % (done, total))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
