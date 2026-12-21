#!/usr/bin/env python3
"""
Positioning pull for the healthcare services return drivers study. Version 1.

Public sources, no keys:
  1. Insider trades: the SEC's quarterly Insider Transactions Data Sets (Forms 3, 4 and 5), from 2015.
     Kept: open-market purchases and sales (transaction codes P and S) in the names in the universe.
  2. Short interest: FINRA's twice-monthly short interest files, from 2018, and FINRA's query service
     for consolidated short interest. Both are tried because it is not clear ahead of time which one
     carries exchange-listed names for which dates.
  3. Daily short sale volume: FINRA's consolidated daily file, from August 2018.

Outputs (folder "output"):
  insider_trades.csv              one row per open-market purchase or sale
  insider_status.csv              one row per quarterly SEC file
  finra_short_interest_files.csv  rows for our names from the twice-monthly files
  finra_short_interest_api.csv    rows for our names from the FINRA query service, if it answers
  short_volume_daily.csv          daily short volume and total volume for our names
  run_log.txt
"""
import csv, io, json, os, sys, time, zipfile, datetime, urllib.request, urllib.error

OUT = "output"
T0 = time.time()
INSIDER_FROM = 2015
SHORT_FILES_FROM = datetime.date(2018, 1, 1)
SHORT_VOLUME_FROM = datetime.date(2018, 8, 1)
SHORT_VOLUME_BUDGET = 35 * 60
# The SEC asks automated tools to identify themselves with a contact address. Change this line to use a different one.
SEC_CONTACT = "Parkman Healthcare Partners research jtrunz@parkmanhp.com"
UAS = [{"User-Agent": "external-factors-research-pull/1.0"}, {}, {"User-Agent": "curl/8.5.0"}]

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


def write_dicts(name, rows, first_cols=()):
    cols = list(first_cols)
    for r in rows:
        for k in r:
            if k not in cols:
                cols.append(k)
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(cols)
        for r in rows:
            w.writerow([r.get(c, "") for c in cols])
    return len(rows)


def get(url, header_sets, timeout=60, data=None, extra=None):
    """Returns (bytes, None) or (None, reason). A 404 is reported straight away without retrying."""
    last = None
    for h in header_sets:
        try:
            hd = dict(h); hd.update(extra or {})
            req = urllib.request.Request(url, data=data, headers=hd)
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read(), None
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code in (404, 400):
                return None, last
            time.sleep(2)
        except Exception as e:
            last = str(e)[:100]; time.sleep(2)
    return None, last


def us_symbol(label):
    return label.split()[0].replace("/", "-").upper()


SYMS = {us_symbol(l): l for l, g in UNIVERSE}


# ----------------------------------------------------------------------------- 1. insider trades
def member(z, suffix):
    for n in z.namelist():
        if n.upper().endswith(suffix):
            return n
    return None


def tsv(z, name):
    return csv.DictReader(io.TextIOWrapper(z.open(name), encoding="utf-8", errors="replace"), delimiter="\t")


def pull_insiders():
    raw, why = get("https://www.sec.gov/files/company_tickers.json", [{"User-Agent": SEC_CONTACT}])
    if raw is None:
        log("Insider trades: SEC ticker list FAILED (%s). Skipped." % why); return
    cik_label = {}
    for v in json.loads(raw.decode("utf-8")).values():
        s = str(v.get("ticker", "")).upper()
        if s in SYMS:
            cik_label[int(v.get("cik_str"))] = SYMS[s]
    log("Insider trades: %d of our names matched to SEC company numbers" % len(cik_label))
    today = datetime.date.today(); rows, status, misses = [], [], 0
    for y in range(INSIDER_FROM, today.year + 1):
        for q in (1, 2, 3, 4):
            if (y, q) > (today.year, (today.month - 1) // 3 + 1):
                continue
            tag = "%dq%d" % (y, q); raw = None
            for host in ("www.sec.gov", "dcm.sec.gov"):
                raw, why = get("https://%s/files/structureddata/data/insider-transactions-data-sets/%s_form345.zip" % (host, tag), [{"User-Agent": SEC_CONTACT}], timeout=180)
                time.sleep(0.5)
                if raw is not None:
                    break
            if raw is None:
                status.append({"quarter_file": tag, "result": "NOT AVAILABLE: %s" % why, "trades_kept": 0}); misses += 1
                continue
            try:
                z = zipfile.ZipFile(io.BytesIO(raw))
                sub, own, trn = member(z, "SUBMISSION.TSV"), member(z, "REPORTINGOWNER.TSV"), member(z, "NONDERIV_TRANS.TSV")
                keep = {}
                for r in tsv(z, sub):
                    try:
                        cik = int(r.get("ISSUERCIK") or 0)
                    except ValueError:
                        continue
                    if cik in cik_label:
                        keep[r.get("ACCESSION_NUMBER")] = {"label": cik_label[cik], "issuer_symbol": r.get("ISSUERTRADINGSYMBOL", ""), "issuer_cik": cik, "filing_date": r.get("FILING_DATE", ""),
                                                           "document_type": r.get("DOCUMENT_TYPE", ""), "plan_10b5_1": r.get("AFF10B5ONE", "")}
                owner = {}
                for r in tsv(z, own):
                    a = r.get("ACCESSION_NUMBER")
                    if a in keep and a not in owner:
                        owner[a] = {"owner_name": r.get("RPTOWNERNAME", ""), "owner_relationship": r.get("RPTOWNER_RELATIONSHIP", ""), "owner_title": r.get("RPTOWNER_TITLE", "")}
                n = 0
                for r in tsv(z, trn):
                    a = r.get("ACCESSION_NUMBER")
                    if a in keep and (r.get("TRANS_CODE") or "").strip().upper() in ("P", "S"):
                        row = dict(keep[a]); row.update(owner.get(a, {}))
                        row.update({"trans_date": r.get("TRANS_DATE", ""), "trans_code": r.get("TRANS_CODE", ""), "shares": r.get("TRANS_SHARES", ""), "price": r.get("TRANS_PRICEPERSHARE", ""),
                                    "acquired_or_disposed": r.get("TRANS_ACQUIRED_DISP_CD", ""), "shares_owned_after": r.get("SHRS_OWND_FOLWNG_TRANS", ""),
                                    "direct_or_indirect": r.get("DIRECT_INDIRECT_OWNERSHIP", ""), "security_title": r.get("SECURITY_TITLE", ""), "accession": a, "quarter_file": tag})
                        rows.append(row); n += 1
                status.append({"quarter_file": tag, "result": "ok", "filings_in_our_names": len(keep), "trades_kept": n})
                log("Insider trades %s: %d filings in our names, %d purchases and sales kept" % (tag, len(keep), n))
            except Exception as e:
                status.append({"quarter_file": tag, "result": "FAILED: %s" % str(e)[:100], "trades_kept": 0})
                log("Insider trades %s FAILED: %s" % (tag, str(e)[:100]))
            write_dicts("insider_trades.csv", rows, ("label", "issuer_symbol", "filing_date", "trans_date", "trans_code", "shares", "price", "owner_name", "owner_relationship", "owner_title"))
            write_dicts("insider_status.csv", status, ("quarter_file", "result", "filings_in_our_names", "trades_kept"))
    log("Insider trades total: %d purchases and sales, %d quarterly files not available" % (len(rows), misses))


# ----------------------------------------------------------------------------- 2. short interest
def settlement_candidates():
    d = SHORT_FILES_FROM; out = []
    while d <= datetime.date.today():
        mid = datetime.date(d.year, d.month, 15)
        nxt = datetime.date(d.year + (d.month == 12), d.month % 12 + 1, 1)
        end = nxt - datetime.timedelta(days=1)
        out += [mid, end]; d = nxt
    return [x for x in out if x <= datetime.date.today()]


def parse_delimited(text):
    lines = text.splitlines()
    if not lines:
        return [], []
    delim = "|" if lines[0].count("|") > lines[0].count(",") else ","
    rdr = csv.reader(lines, delimiter=delim)
    header = [h.strip() for h in next(rdr)]
    return header, rdr


def pull_short_interest_files():
    rows, got, fails = [], 0, 0
    for target in settlement_candidates():
        text = None
        for back in range(0, 5):                                  # settlement falls on the business day on or before the 15th and month end
            d = target - datetime.timedelta(days=back)
            if d.weekday() >= 5:
                continue
            raw, why = get("https://cdn.finra.org/equity/otcmarket/biweekly/shrt%s.csv" % d.strftime("%Y%m%d"), UAS, timeout=90)
            if raw is not None:
                text = raw.decode("utf-8", errors="replace"); break
        if text is None:
            fails += 1
            if got == 0 and fails >= 8:
                log("Short interest files: the first eight dates all failed (%s). Skipped." % why); break
            continue
        header, rdr = parse_delimited(text)
        si = next((i for i, h in enumerate(header) if "symbol" in h.lower()), None)
        if si is None:
            fails += 1; continue
        n = 0
        for r in rdr:
            if len(r) > si and r[si].strip().upper() in SYMS:
                row = {"file_date": d.isoformat(), "label": SYMS[r[si].strip().upper()]}
                row.update({header[i]: r[i] for i in range(min(len(header), len(r)))})
                rows.append(row); n += 1
        got += 1
        if got % 20 == 0:
            log("Short interest files: %d read, latest %s with %d of our names" % (got, d.isoformat(), n))
            write_dicts("finra_short_interest_files.csv", rows, ("file_date", "label"))
        time.sleep(0.2)
    write_dicts("finra_short_interest_files.csv", rows, ("file_date", "label"))
    log("Short interest files total: %d files read, %d rows for our names, %d names seen" % (got, len(rows), len({r["label"] for r in rows})))


def pull_short_interest_api():
    rows, fails, ok = [], 0, 0
    for sym, label in SYMS.items():
        body = json.dumps({"compareFilters": [{"compareType": "EQUAL", "fieldName": "symbolCode", "fieldValue": sym}], "limit": 5000}).encode()
        raw, why = get("https://api.finra.org/data/group/otcMarket/name/consolidatedShortInterest", UAS[:2], timeout=60, data=body, extra={"Content-Type": "application/json", "Accept": "application/json"})
        recs = None
        if raw is not None:
            try:
                recs = json.loads(raw.decode("utf-8"))
            except Exception:
                recs = None
        if not isinstance(recs, list):
            fails += 1
            if ok == 0 and fails >= 4:
                log("Short interest query service did not answer without credentials (%s). Skipped." % why); break
            continue
        ok += 1
        for r in recs:
            row = {"label": label}; row.update(r); rows.append(row)
        time.sleep(0.25)
    write_dicts("finra_short_interest_api.csv", rows, ("label", "symbolCode", "settlementDate"))
    log("Short interest query service total: %d names answered, %d rows" % (ok, len(rows)))


# ----------------------------------------------------------------------------- 3. daily short sale volume
def pull_short_volume():
    started = time.time(); rows, got, fails = [], 0, 0
    d = datetime.date.today()
    while d >= SHORT_VOLUME_FROM:                                # newest first, so a run cut short still has recent years
        if d.weekday() < 5:
            if time.time() - started > SHORT_VOLUME_BUDGET:
                log("Daily short volume: time budget used at %s. Earlier days not read." % d.isoformat()); break
            raw, why = get("https://cdn.finra.org/equity/regsho/daily/CNMSshvol%s.txt" % d.strftime("%Y%m%d"), UAS, timeout=60)
            if raw is None:
                fails += 1
                if got == 0 and fails >= 12:
                    log("Daily short volume: the first twelve days all failed (%s). Skipped." % why); break
            else:
                header, rdr = parse_delimited(raw.decode("utf-8", errors="replace"))
                idx = {h.lower(): i for i, h in enumerate(header)}
                si = idx.get("symbol")
                if si is not None:
                    for r in rdr:
                        if len(r) > si and r[si].strip().upper() in SYMS:
                            rows.append({"date": d.isoformat(), "label": SYMS[r[si].strip().upper()], "short_volume": r[idx["shortvolume"]] if "shortvolume" in idx else "",
                                         "short_exempt_volume": r[idx["shortexemptvolume"]] if "shortexemptvolume" in idx else "", "total_volume": r[idx["totalvolume"]] if "totalvolume" in idx else ""})
                    got += 1
                    if got % 250 == 0:
                        log("Daily short volume: %d days read, back to %s" % (got, d.isoformat()))
                        write_dicts("short_volume_daily.csv", rows, ("date", "label"))
        d -= datetime.timedelta(days=1)
    write_dicts("short_volume_daily.csv", rows, ("date", "label"))
    log("Daily short volume total: %d days read, %d rows" % (got, len(rows)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d US names." % len(SYMS))
    for name, fn in (("Insider trades", pull_insiders), ("Short interest files", pull_short_interest_files), ("Short interest query service", pull_short_interest_api), ("Daily short volume", pull_short_volume)):
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, str(e)[:160]))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
