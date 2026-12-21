#!/usr/bin/env python3
"""
Ownership pull for the healthcare services return drivers study. Version 1.

Source: SEC only. Public, no keys.
  1. Fails to deliver: the SEC's twice-monthly files, from 2015. Kept: rows for names in the universe.
     These files also give the CUSIP for each ticker, which step 2 needs.
  2. Institutional holdings: the SEC's quarterly Form 13F data sets. For each name and quarter the script
     keeps the number of managers holding it, the shares and value they reported, and the ten largest holders.

Outputs (folder "output"):
  fails_to_deliver.csv        one row per name and settlement date with fails
  ticker_cusip_map.csv        the CUSIPs found for each ticker
  holdings_13f_summary.csv    one row per name and quarter: managers, shares, value, put and call positions
  holdings_13f_top.csv        the ten largest reported holders per name and quarter
  ownership_status.csv        one row per SEC file read
  run_log.txt
"""
import csv, io, json, os, re, sys, time, zipfile, datetime, urllib.request, urllib.error

OUT = "output"
T0 = time.time()
# The SEC asks automated tools to identify themselves with a contact address. Change this line to use a different one.
SEC_CONTACT = "Parkman Healthcare Partners research jtrunz@parkmanhp.com"
PAUSE = 0.15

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


def sec_get(url, tries=4, timeout=120):
    """Returns (bytes, None) or (None, reason). Backs off when the SEC asks us to slow down."""
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": SEC_CONTACT})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                raw = r.read()
            time.sleep(PAUSE)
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


SYMS = {us_symbol(l): l for l, g in UNIVERSE}
GROUP_OF = dict(UNIVERSE)

FROM_YEAR = 2015
BUDGET_13F = 75 * 60


def links(page_url, pattern):
    raw, why = sec_get(page_url)
    if raw is None:
        log("Could not read %s (%s)" % (page_url, why)); return []
    found = re.findall(pattern, raw.decode("utf-8", errors="replace"), flags=re.I)
    out = []
    for h in found:
        u = h if h.startswith("http") else "https://www.sec.gov" + h
        if u not in out:
            out.append(u)
    return out


def member(z, key):
    for n in z.namelist():
        if key in n.upper():
            return n
    return None


def lower_keys(row):
    return {(k or "").strip().lower(): (v or "").strip() for k, v in row.items()}


# ----------------------------------------------------------------------------- 1. fails to deliver
def pull_fails(status):
    urls = links("https://www.sec.gov/data-research/sec-markets-data/fails-deliver-data", r'href="([^"]*cnsfails\d{6}[ab]\.zip)"')
    if not urls:                                            # fall back to the usual file names
        today = datetime.date.today()
        urls = ["https://www.sec.gov/files/data/fails-deliver-data/cnsfails%d%02d%s.zip" % (y, m, h) for y in range(FROM_YEAR, today.year + 1) for m in range(1, 13) for h in "ab" if (y, m) <= (today.year, today.month)]
        log("Fails to deliver: file list not found on the page, trying %d standard file names" % len(urls))
    urls = [u for u in urls if int(re.search(r"cnsfails(\d{4})", u).group(1)) >= FROM_YEAR]
    rows, cusips, got = [], {}, 0
    for u in sorted(urls):
        tag = re.search(r"cnsfails(\d{6}[ab])", u).group(1)
        raw, why = sec_get(u)
        if raw is None:
            status.append(("fails to deliver", tag, "NOT AVAILABLE: %s" % why, 0)); continue
        try:
            z = zipfile.ZipFile(io.BytesIO(raw)); text = z.read(z.namelist()[0]).decode("latin-1")
            lines = text.splitlines(); head_ = [h.strip().upper() for h in lines[0].split("|")]
            ci, si, di, qi, pi = head_.index("CUSIP"), head_.index("SYMBOL"), 0, next(i for i, h in enumerate(head_) if h.startswith("QUANTITY")), head_.index("PRICE") if "PRICE" in head_ else None
            n = 0
            for line in lines[1:]:
                p = line.split("|")
                if len(p) <= max(ci, si, qi):
                    continue
                s = p[si].strip().upper()
                if s in SYMS:
                    rows.append((SYMS[s], s, p[di].strip(), p[ci].strip(), p[qi].strip(), p[pi].strip() if pi is not None and len(p) > pi else "")); n += 1
                    cusips.setdefault(s, {}); cusips[s][p[ci].strip()] = cusips[s].get(p[ci].strip(), 0) + 1
            status.append(("fails to deliver", tag, "ok", n)); got += 1
        except Exception as e:
            status.append(("fails to deliver", tag, "FAILED: %s" % str(e)[:100], 0))
        if got and got % 40 == 0:
            log("Fails to deliver: %d files read, %d rows for our names" % (got, len(rows)))
    write_rows("fails_to_deliver.csv", ["label", "symbol", "settlement_date", "cusip", "fails_quantity", "price"], rows)
    write_rows("ticker_cusip_map.csv", ["label", "symbol", "cusip", "times_seen"], [(SYMS[s], s, c, k) for s, d in sorted(cusips.items()) for c, k in sorted(d.items(), key=lambda x: -x[1])])
    log("Fails to deliver total: %d files read, %d rows, CUSIPs found for %d of %d names" % (got, len(rows), len(cusips), len(SYMS)))
    return {c: s for s, d in cusips.items() for c in d}


# ----------------------------------------------------------------------------- 2. Form 13F holdings
def pull_13f(cusip_sym, status):
    if not cusip_sym:
        log("Form 13F: no CUSIPs available, so holdings cannot be matched. Skipped."); return
    urls = links("https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets", r'href="([^"]*form13f[^"]*\.zip)"')
    def year_of(u):
        m = re.findall(r"(20\d\d)", u.rsplit("/", 1)[-1]); return int(m[-1]) if m else 0
    urls = sorted([u for u in urls if year_of(u) >= FROM_YEAR], key=lambda u: (year_of(u), u), reverse=True)     # newest first
    log("Form 13F: %d quarterly files listed from %d" % (len(urls), FROM_YEAR))
    started = time.time(); summ, top = [], []
    for u in urls:
        tag = u.rsplit("/", 1)[-1].replace(".zip", "")
        if time.time() - started > BUDGET_13F:
            status.append(("13F", tag, "SKIPPED, time budget", 0)); continue
        raw, why = sec_get(u, timeout=600)
        if raw is None:
            status.append(("13F", tag, "NOT AVAILABLE: %s" % why, 0)); continue
        try:
            z = zipfile.ZipFile(io.BytesIO(raw)); del raw
            sub, cov, info = member(z, "SUBMISSION"), member(z, "COVERPAGE"), member(z, "INFOTABLE")
            period, cik, name = {}, {}, {}
            for r in csv.DictReader(io.TextIOWrapper(z.open(sub), encoding="utf-8", errors="replace"), delimiter="\t"):
                r = lower_keys(r); period[r.get("accession_number")] = r.get("periodofreport", ""); cik[r.get("accession_number")] = r.get("cik", "")
            for r in csv.DictReader(io.TextIOWrapper(z.open(cov), encoding="utf-8", errors="replace"), delimiter="\t"):
                r = lower_keys(r); name[r.get("accession_number")] = r.get("filingmanager_name", "")
            agg, holders = {}, {}
            for r in csv.DictReader(io.TextIOWrapper(z.open(info), encoding="utf-8", errors="replace"), delimiter="\t"):
                r = lower_keys(r); c = r.get("cusip", "").upper()
                if c not in cusip_sym:
                    continue
                a = r.get("accession_number"); key = (period.get(a, ""), cusip_sym[c])
                try:
                    sh = float(r.get("sshprnamt") or 0); val = float(r.get("value") or 0)
                except ValueError:
                    continue
                pc = r.get("putcall", "").upper(); g = agg.setdefault(key, {"mgr": set(), "sh": 0.0, "val": 0.0, "put": 0.0, "call": 0.0})
                if pc == "PUT": g["put"] += sh
                elif pc == "CALL": g["call"] += sh
                elif r.get("sshprnamttype", "SH").upper() == "SH":
                    g["mgr"].add(cik.get(a, a)); g["sh"] += sh; g["val"] += val
                    hk = (key, cik.get(a, a)); holders[hk] = (holders.get(hk, (0.0, ""))[0] + sh, name.get(a, ""))
            for (per, s), g in agg.items():
                summ.append((SYMS[s], s, per, tag, len(g["mgr"]), g["sh"], g["val"], g["put"], g["call"]))
            byk = {}
            for (key, mc), (sh, nm) in holders.items():
                byk.setdefault(key, []).append((sh, nm, mc))
            for (per, s), lst in byk.items():
                for rank, (sh, nm, mc) in enumerate(sorted(lst, reverse=True)[:10], start=1):
                    top.append((SYMS[s], s, per, tag, rank, nm, mc, sh))
            status.append(("13F", tag, "ok", len(agg)))
            log("Form 13F %s: %d name and quarter rows" % (tag, len(agg)))
        except Exception as e:
            status.append(("13F", tag, "FAILED: %s" % str(e)[:100], 0)); log("Form 13F %s FAILED: %s" % (tag, str(e)[:100]))
        write_rows("holdings_13f_summary.csv", ["label", "symbol", "period_of_report", "sec_file", "managers", "shares", "value_as_reported", "put_shares", "call_shares"], summ)
        write_rows("holdings_13f_top.csv", ["label", "symbol", "period_of_report", "sec_file", "rank", "manager", "manager_cik", "shares"], top)
    log("Form 13F total: %d name and quarter rows" % len(summ))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d US names." % len(SYMS))
    status = []; cusip_sym = {}
    try:
        cusip_sym = pull_fails(status)
    except Exception as e:
        log("Fails to deliver block FAILED: %s" % str(e)[:160])
    write_rows("ownership_status.csv", ["block", "sec_file", "result", "rows"], status)
    try:
        pull_13f(cusip_sym, status)
    except Exception as e:
        log("Form 13F block FAILED: %s" % str(e)[:160])
    write_rows("ownership_status.csv", ["block", "sec_file", "result", "rows"], status)
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
