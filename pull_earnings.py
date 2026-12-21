#!/usr/bin/env python3
"""
Earnings pull for the healthcare services return drivers study. Version 1.

Two public sources, no keys:
  1. SEC EDGAR: every 8-K that reports results (Item 2.02) for each US filer in the universe, from 1/1/2015,
     with the filing date and the time the SEC accepted it. This is the primary source for earnings dates.
  2. Yahoo Finance: earnings dates with the EPS estimate and the reported EPS, where Yahoo has them.
     This is a rough stand-in for the consensus surprise and is lower quality than Bloomberg.

Outputs (folder "output"):
  edgar_earnings_8k.csv      one row per results 8-K
  edgar_status.csv           one row per ticker: SEC company number, result, count, first and last date
  yahoo_earnings_dates.csv   one row per earnings date Yahoo lists, with estimate, reported EPS and surprise
  yahoo_status.csv           one row per ticker
  run_log.txt

Foreign listings do not file 8-Ks, so they appear only in the Yahoo file, if at all.
Names that were acquired or delisted are usually missing from the SEC ticker list and from Yahoo.
"""
import csv, json, os, sys, time, datetime, urllib.request, urllib.error

START = "2015-01-01"
OUT = "output"
T0 = time.time()
# The SEC asks automated tools to identify themselves with a contact address. Change this line to use a different one.
SEC_CONTACT = "Parkman Healthcare Partners research jtrunz@parkmanhp.com"

UNIVERSE = [
    # label as in the worksheet, Yahoo symbol, group
    ('CYH', 'CYH', 'HOSPITALS'),
    ('UHS', 'UHS', 'HOSPITALS'),
    ('SPI LN', 'SPI.L', 'HOSPITALS'),
    ('THC', 'THC', 'HOSPITALS'),
    ('ARDT US', 'ARDT', 'HOSPITALS'),
    ('NUTX US', 'NUTX', 'HOSPITALS'),
    ('HCA', 'HCA', 'HOSPITALS'),
    ('MOH US', 'MOH', 'LEGACY PAYOR'),
    ('HUM', 'HUM', 'LEGACY PAYOR'),
    ('UNH', 'UNH', 'LEGACY PAYOR'),
    ('ELV US', 'ELV', 'LEGACY PAYOR'),
    ('CNC', 'CNC', 'LEGACY PAYOR'),
    ('CI', 'CI', 'LEGACY PAYOR'),
    ('CLOV US', 'CLOV', 'EMERGING PAYOR'),
    ('ALHC US', 'ALHC', 'EMERGING PAYOR'),
    ('OSCR US', 'OSCR', 'EMERGING PAYOR'),
    ('INNV US', 'INNV', 'EMERGING RISK PROVIDER'),
    ('PRVA US', 'PRVA', 'EMERGING RISK PROVIDER'),
    ('EVH US', 'EVH', 'EMERGING RISK PROVIDER'),
    ('AGL US', 'AGL', 'EMERGING RISK PROVIDER'),
    ('STLN US', 'STLN', 'EMERGING RISK PROVIDER'),
    ('ASTH US', 'ASTH', 'EMERGING RISK PROVIDER'),
    ('WBA', 'WBA', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('OPCH US', 'OPCH', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('BTSG US', 'BTSG', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('PGNY US', 'PGNY', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('CVS', 'CVS', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('GRDN US', 'GRDN', 'DRUG RETAIL & PHARMACY SERVICES'),
    ('CYRX US', 'CYRX', 'DISTRIBUTORS'),
    ('OMI', 'OMI', 'DISTRIBUTORS'),
    ('MDLN US', 'MDLN', 'DISTRIBUTORS'),
    ('CAH', 'CAH', 'DISTRIBUTORS'),
    ('AHCO US', 'AHCO', 'DISTRIBUTORS'),
    ('MCK', 'MCK', 'DISTRIBUTORS'),
    ('COR US', 'COR', 'DISTRIBUTORS'),
    ('AMBEA SS', 'AMBEA.ST', 'HEALTH/BEHAVIORAL SERVICES'),
    ('LFST US', 'LFST', 'HEALTH/BEHAVIORAL SERVICES'),
    ('KOO LN', 'KOO.L', 'HEALTH/BEHAVIORAL SERVICES'),
    ('MODV US', 'MODV', 'HEALTH/BEHAVIORAL SERVICES'),
    ('ACHC', 'ACHC', 'HEALTH/BEHAVIORAL SERVICES'),
    ('CRVL', 'CRVL', 'HEALTH/BEHAVIORAL SERVICES'),
    ('MMS', 'MMS', 'HEALTH/BEHAVIORAL SERVICES'),
    ('FME GY', 'FME.DE', 'DIALYSIS'),
    ('FMS', 'FMS', 'DIALYSIS'),
    ('DVA', 'DVA', 'DIALYSIS'),
    ('DCGO US', 'DCGO', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('JYNT US', 'JYNT', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('SGRY', 'SGRY', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('USPH', 'USPH', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('CON US', 'CON', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('RDNT US', 'RDNT', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('LMRI US', 'LMRI', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('AMN', 'AMN', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('MD', 'MD', 'PHYSICIAN/FACILITY MANAGEMENT/STAFFING'),
    ('AVAH US', 'AVAH', 'POST ACUTE'),
    ('PACS US', 'PACS', 'POST ACUTE'),
    ('SEM', 'SEM', 'POST ACUTE'),
    ('HCSG', 'HCSG', 'POST ACUTE'),
    ('PNTG US', 'PNTG', 'POST ACUTE'),
    ('NHC', 'NHC', 'POST ACUTE'),
    ('ENSG', 'ENSG', 'POST ACUTE'),
    ('EHC', 'EHC', 'POST ACUTE'),
    ('AMED', 'AMED', 'HOME HEALTH'),
    ('EHAB US', 'EHAB', 'HOME HEALTH'),
    ('CHE', 'CHE', 'HOME HEALTH'),
    ('ADUS', 'ADUS', 'HOME HEALTH'),
    ('LFMD US', 'LFMD', 'HCIT'),
    ('CLVT US', 'CLVT', 'HCIT'),
    ('MDRX', 'MDRX', 'HCIT'),
    ('AMWL US', 'AMWL', 'HCIT'),
    ('DH US', 'DH', 'HCIT'),
    ('TDOC US', 'TDOC', 'HCIT'),
    ('HNGE US', 'HNGE', 'HCIT'),
    ('OMCL', 'OMCL', 'HCIT'),
    ('VEEV US', 'VEEV', 'HCIT'),
    ('DOCS US', 'DOCS', 'HCIT'),
    ('SECTB SS', 'SECT-B.ST', 'HCIT'),
    ('PME AU', 'PME.AX', 'HCIT'),
    ('M7T AU', 'M7T.AX', 'HCIT'),
    ('PINC', 'PINC', 'HCIT'),
    ('OMDA US', 'OMDA', 'HCIT'),
    ('PHR US', 'PHR', 'HCIT'),
    ('HQY', 'HQY', 'HCIT'),
    ('OPRX US', 'OPRX', 'HCIT'),
    ('WAY US', 'WAY', 'HCIT'),
    ('HSTM', 'HSTM', 'HCIT'),
    ('CCSI US', 'CCSI', 'HCIT'),
    ('HIMS US', 'HIMS', 'HCIT'),
    ('GDRX US', 'GDRX', 'HCIT'),
    ('HCAT US', 'HCAT', 'HCIT'),
    ('CTEV US', 'CTEV', 'HCIT'),
    ('ODD US', 'ODD', 'HCIT'),
    ('CERT US', 'CERT', 'CROs/PHARMA SERVICES'),
    ('ICLR', 'ICLR', 'CROs/PHARMA SERVICES'),
    ('CRL', 'CRL', 'CROs/PHARMA SERVICES'),
    ('UPR LN', 'UPR.L', 'CROs/PHARMA SERVICES'),
    ('IQV US', 'IQV', 'CROs/PHARMA SERVICES'),
    ('FTRE US', 'FTRE', 'CROs/PHARMA SERVICES'),
    ('MEDP', 'MEDP', 'CROs/PHARMA SERVICES'),
    ('IPA US', 'IPA', 'CROs/PHARMA SERVICES'),
    ('NOTV US', 'NOTV', 'CROs/PHARMA SERVICES'),
    ('SLP US', 'SLP', 'CROs/PHARMA SERVICES'),
    ('ABCL US', 'ABCL', 'CROs/PHARMA SERVICES'),
    ('SYNG IN', 'SYNGENE.NS', 'CROs/PHARMA SERVICES'),
    ('HVO LN', 'HVO.L', 'CROs/PHARMA SERVICES'),
    ('GXI GY', 'GXI.DE', 'CMOs/PHARMA SERVICES'),
    ('1SXP GR', '1SXP.DE', 'CMOs/PHARMA SERVICES'),
    ('YPSN SW', 'YPSN.SW', 'CMOs/PHARMA SERVICES'),
    ('SFZN SW', 'SFZN.SW', 'CMOs/PHARMA SERVICES'),
    ('CSBR', 'CSBR', 'CMOs/PHARMA SERVICES'),
    ('PPGN SW', 'PPGN.SW', 'CMOs/PHARMA SERVICES'),
    ('BANB SW', 'BANB.SW', 'CMOs/PHARMA SERVICES'),
    ('DAE SW', 'DAE.SW', 'CMOs/PHARMA SERVICES'),
    ('LONN SW', 'LONN.SW', 'CMOs/PHARMA SERVICES'),
    ('WST US', 'WST', 'CMOs/PHARMA SERVICES'),
    ('ROVI SM', 'ROVI.MC', 'CMOs/PHARMA SERVICES'),
    ('CDMO', 'CDMO', 'CMOs/PHARMA SERVICES'),
    ('CTLT', 'CTLT', 'CMOs/PHARMA SERVICES'),
    ('STSS US', 'STSS', 'CMOs/PHARMA SERVICES'),
    ('LFCR US', 'LFCR', 'CMOs/PHARMA SERVICES'),
    ('STVN US', 'STVN', 'CMOs/PHARMA SERVICES'),
    ('2359 HK', '2359.HK', 'CMOs/PHARMA SERVICES'),
    ('300347 CH', '300347.SZ', 'CMOs/PHARMA SERVICES'),
    ('IXI LN', 'IXI.L', 'CMOs/PHARMA SERVICES'),
    ('ATR US', 'ATR', 'CMOs/PHARMA SERVICES'),
    ('2269 HK', '2269.HK', 'CMOs/PHARMA SERVICES'),
    ('2268 HK', '2268.HK', 'CMOs/PHARMA SERVICES'),
    ('1548 HK', '1548.HK', 'CMOs/PHARMA SERVICES'),
    ('068270 KS', '068270.KS', 'CMOs/PHARMA SERVICES'),
    ('207940 KS', '207940.KS', 'CMOs/PHARMA SERVICES'),
    ('NEO', 'NEO', 'DIAGNOSTIC SERVICES'),
    ('DGX', 'DGX', 'DIAGNOSTIC SERVICES'),
    ('LH', 'LH', 'DIAGNOSTIC SERVICES'),
    ('STMN SW', 'STMN.SW', 'DENTAL'),
    ('DNTL CN', 'DNTL.TO', 'DENTAL'),
    ('PDCO US', 'PDCO', 'DENTAL'),
    ('ZIMV US', 'ZIMV', 'DENTAL'),
    ('ALGN US', 'ALGN', 'DENTAL'),
    ('NVST US', 'NVST', 'DENTAL'),
    ('XRAY US', 'XRAY', 'DENTAL'),
    ('HSIC US', 'HSIC', 'DENTAL'),
    ('VIRP FP', 'VIRP.PA', 'VET'),
    ('PAHC', 'PAHC', 'VET'),
    ('IDXX', 'IDXX', 'VET'),
    ('PETQ', 'PETQ', 'VET'),
    ('CVSG LN', 'CVSG.L', 'VET'),
    ('VIMIAN SS', 'VIMIAN.ST', 'VET'),
    ('CHWY US', 'CHWY', 'VET'),
    ('ELAN', 'ELAN', 'VET'),
    ('TRUP', 'TRUP', 'VET'),
    ('PETS', 'PETS', 'VET'),
    ('ZTS', 'ZTS', 'VET'),
    ('WOOF US', 'WOOF', 'VET'),
    ('EHTH', 'EHTH', 'PRIVATE EXCHANGES'),
    ('GOCO US', 'GOCO', 'PRIVATE EXCHANGES'),
    ('AON', 'AON', 'PRIVATE EXCHANGES'),
    ('SLQT US', 'SLQT', 'PRIVATE EXCHANGES'),
    ('RB/ LN', 'RKT.L', 'OTHER HC SERVICES'),
    ('SRCL', 'SRCL', 'OTHER HC SERVICES'),
    ('WCN', 'WCN', 'OTHER HC SERVICES'),
    ('SCI', 'SCI', 'OTHER HC SERVICES'),
    ('GTII CN', 'GTII.CN', 'CANNABIS'),
    ('CRLBF US', 'CRLBF', 'CANNABIS'),
    ('GDNS CN', 'GDNS.CN', 'CANNABIS'),
    ('HEXO CN', 'HEXO.TO', 'CANNABIS'),
    ('IAN CN', 'IAN.CN', 'CANNABIS'),
    ('JUSHF US', 'JUSHF', 'CANNABIS'),
    ('LFLY US', 'LFLY', 'CANNABIS'),
    ('MMEN CN', 'MMEN.CN', 'CANNABIS'),
    ('SLHG CN', 'SLHG.V', 'CANNABIS'),
    ('TRUL CN', 'TRUL.CN', 'CANNABIS'),
    ('CRON', 'CRON', 'CANNABIS'),
    ('GRWG US', 'GRWG', 'CANNABIS'),
    ('CGC US', 'CGC', 'CANNABIS'),
    ('ACB CN', 'ACB.TO', 'CANNABIS'),
    ('TLRY US', 'TLRY', 'CANNABIS'),
    ('HYFM US', 'HYFM', 'CANNABIS'),
    ('GNLN US', 'GNLN', 'CANNABIS'),
    ('KHRN CN', 'KHRN.V', 'MEDICAL CANNABIS'),
    ('OGI US', 'OGI', 'MEDICAL CANNABIS'),
    ('WEED CN', 'WEED.TO', 'MEDICAL CANNABIS'),
    ('MPT US', 'MPT', 'HEALTHCARE REITs'),
    ('ARE', 'ARE', 'HEALTHCARE REITs'),
    ('CPINV BB', 'CPINV.BR', 'HEALTHCARE REITs'),
    ('OHI', 'OHI', 'HEALTHCARE REITs'),
    ('HR US', 'HR', 'HEALTHCARE REITs'),
    ('AHR US', 'AHR', 'HEALTHCARE REITs'),
    ('RYM NZ', 'RYM.NZ', 'HEALTHCARE REITs'),
    ('OCA NZ', 'OCA.NZ', 'HEALTHCARE REITs'),
    ('SUM NZ', 'SUM.NZ', 'HEALTHCARE REITs'),
    ('SGP AU', 'SGP.AX', 'HEALTHCARE REITs'),
    ('LIC AU', 'LIC.AX', 'HEALTHCARE REITs'),
    ('INA AU', 'INA.AX', 'HEALTHCARE REITs'),
    ('REG AU', 'REG.AX', 'HEALTHCARE REITs'),
    ('WELL', 'WELL', 'HEALTHCARE REITs'),
    ('SNDA US', 'SNDA', 'HEALTHCARE REITs'),
    ('NHI US', 'NHI', 'HEALTHCARE REITs'),
    ('JAN US', 'JAN', 'HEALTHCARE REITs'),
    ('THRL LN', 'THRL.L', 'HEALTHCARE REITs'),
    ('SBRA', 'SBRA', 'HEALTHCARE REITs'),
    ('DOC', 'DOC', 'HEALTHCARE REITs'),
    ('CTRE', 'CTRE', 'HEALTHCARE REITs'),
    ('VTR', 'VTR', 'HEALTHCARE REITs'),
    ('CLARI FP', 'CLARI.PA', 'HEALTHCARE REITs'),
    ('BKD', 'BKD', 'HEALTHCARE REITs'),
    ('ILMN US', 'ILMN', 'LST Trunz #2'),
    ('TXG US', 'TXG', 'LST Trunz #2'),
    ('SEER US', 'SEER', 'LST Trunz #2'),
    ('TKNO US', 'TKNO', 'LST Trunz #2'),
    ('MRVI US', 'MRVI', 'LST Trunz #2'),
    ('ENTG US', 'ENTG', 'LST Trunz #2'),
    ('ADPT US', 'ADPT', 'LST Trunz #2'),
    ('BRKR', 'BRKR', 'LST Trunz #2'),
    ('XVIVO SS', 'XVIVO.ST', 'LST Trunz #2'),
    ('GRAL US', 'GRAL', 'LST Trunz #2'),
    ('4543 JT', '4543.T', 'LST Trunz #2'),
    ('VITR SS', 'VITR.ST', 'LST Trunz #2'),
    ('AZTA US', 'AZTA', 'LST Trunz #2'),
    ('CTKB US', 'CTKB', 'LST Trunz #2'),
    ('MASS US', 'MASS', 'LST Trunz #2'),
    ('A', 'A', 'LST Trunz #2'),
    ('RVTY US', 'RVTY', 'LST Trunz #2'),
    ('RGEN', 'RGEN', 'LST Trunz #2'),
    ('NAUT US', 'NAUT', 'LST Trunz #2'),
    ('WAT US', 'WAT', 'LST Trunz #2'),
    ('PACB US', 'PACB', 'LST Trunz #2'),
    ('MLAB', 'MLAB', 'LST Trunz #2'),
    ('AVTR US', 'AVTR', 'LST Trunz #2'),
    ('BLFS US', 'BLFS', 'LST Trunz #2'),
    ('BIOT SS', 'BIOT.ST', 'LST Trunz #2'),
    ('MXCT LN', 'MXCT.L', 'LST Trunz #2'),
    ('OMIC US', 'OMIC', 'LST Trunz #2'),
    ('RPID US', 'RPID', 'LST Trunz #2'),
    ('SCND US', 'SCND', 'LST Trunz #2'),
    ('TECH US', 'TECH', 'LST Trunz #2'),
    ('DYAI US', 'DYAI', 'LST Trunz #2'),
    ('MDT', 'MDT', 'LST Trunz #2'),
    ('6869 JT', '6869.T', 'LST Trunz #2'),
    ('SRT3 GY', 'SRT3.DE', 'LST Trunz #2'),
    ('BAX', 'BAX', 'LST Trunz #2'),
    ('BNGO US', 'BNGO', 'LST Trunz #2'),
    ('CDXS US', 'CDXS', 'LST Trunz #2'),
    ('HBIO', 'HBIO', 'LST Trunz #2'),
    ('DHR', 'DHR', 'LST Trunz #2'),
    ('TMO', 'TMO', 'LST Trunz #2'),
    ('ABT', 'ABT', 'LST Trunz #2'),
    ('BIO', 'BIO', 'LST Trunz #2'),
    ('JNJ', 'JNJ', 'LST Trunz #2'),
    ('BDX', 'BDX', 'LST Trunz #2'),
    ('MTD', 'MTD', 'LST Trunz #2'),
    ('OXB LN', 'OXB.L', 'LST Trunz #2'),
    ('ABSI US', 'ABSI', 'LST Trunz #2'),
    ('CAI US', 'CAI', 'LST Trunz #2'),
    ('DXCM US', 'DXCM', 'LST Trunz #2'),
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


def write_csv(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


# ----------------------------------------------------------------------------- 1. SEC EDGAR
def sec_get(url, tries=3):
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": SEC_CONTACT, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.loads(r.read().decode("utf-8", errors="replace"))
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code == 404:
                break
            time.sleep(2 + 3 * i)
        except Exception as e:
            last = str(e)[:100]; time.sleep(2 + 3 * i)
    raise RuntimeError(last)


def us_symbol(label):
    parts = label.split()
    if len(parts) == 1 or parts[-1] == "US":
        return parts[0].replace("/", "-").upper()
    return None


def results_8ks(block, cik):
    out = []
    forms = block.get("form") or []
    for i, form in enumerate(forms):
        if form not in ("8-K", "8-K/A"):
            continue
        items = (block.get("items") or [""] * len(forms))[i] or ""
        if "2.02" not in [x.strip() for x in items.split(",")]:
            continue
        d = (block.get("filingDate") or [""] * len(forms))[i]
        if d < START:
            continue
        acc = (block.get("accessionNumber") or [""] * len(forms))[i]
        doc = (block.get("primaryDocument") or [""] * len(forms))[i]
        url = "https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-", ""), doc) if acc else ""
        out.append((d, (block.get("acceptanceDateTime") or [""] * len(forms))[i], form, items, (block.get("reportDate") or [""] * len(forms))[i], acc, url))
    return out


def pull_edgar():
    try:
        tick = sec_get("https://www.sec.gov/files/company_tickers.json")
        cik_of = {str(v.get("ticker", "")).upper(): int(v.get("cik_str")) for v in tick.values()}
        log("SEC ticker list: %d tickers" % len(cik_of))
    except Exception as e:
        log("SEC ticker list FAILED: %s. No SEC filings pulled." % e)
        write_csv("edgar_status.csv", ["label", "sec_symbol", "group", "cik", "result", "results_8ks", "first_date", "last_date"], [])
        return
    rows, status = [], []
    for n, (label, ysym, grp) in enumerate(UNIVERSE):
        sym = us_symbol(label)
        if sym is None:
            status.append((label, "", grp, "", "Foreign listing, no 8-Ks", 0, "", "")); continue
        cik = cik_of.get(sym)
        if cik is None:
            status.append((label, sym, grp, "", "NOT FOUND in the SEC ticker list", 0, "", "")); continue
        try:
            sub = sec_get("https://data.sec.gov/submissions/CIK%010d.json" % cik); time.sleep(0.15)
            found = results_8ks((sub.get("filings") or {}).get("recent") or {}, cik)
            for extra in (sub.get("filings") or {}).get("files") or []:
                if (extra.get("filingTo") or "9999") < START:
                    continue
                more = sec_get("https://data.sec.gov/submissions/%s" % extra.get("name")); time.sleep(0.15)
                found += results_8ks(more, cik)
            found = sorted(set(found))
            rows += [(label, sym, grp, cik) + f for f in found]
            status.append((label, sym, grp, cik, "ok", len(found), found[0][0] if found else "", found[-1][0] if found else ""))
        except Exception as e:
            status.append((label, sym, grp, cik, "FAILED: %s" % str(e)[:100], 0, "", ""))
        if (n + 1) % 40 == 0:
            log("SEC: %d of %d tickers done, %d results filings so far" % (n + 1, len(UNIVERSE), len(rows)))
            write_csv("edgar_status.csv", ["label", "sec_symbol", "group", "cik", "result", "results_8ks", "first_date", "last_date"], status)
    write_csv("edgar_earnings_8k.csv", ["label", "sec_symbol", "group", "cik", "filing_date", "accepted_datetime", "form", "items", "report_date", "accession", "url"], rows)
    write_csv("edgar_status.csv", ["label", "sec_symbol", "group", "cik", "result", "results_8ks", "first_date", "last_date"], status)
    log("SEC total: %d results filings for %d tickers" % (len(rows), sum(1 for s in status if s[4] == "ok")))


# ----------------------------------------------------------------------------- 2. Yahoo earnings dates
def pull_yahoo():
    hdr = ["label", "yahoo_symbol", "group", "result", "dates", "first_date", "last_date"]
    try:
        import yfinance as yf
    except Exception as e:
        log("Yahoo earnings dates skipped: the yfinance library is not available (%s)" % str(e)[:80])
        write_csv("yahoo_status.csv", hdr, []); return
    rows, status, streak, got = [], [], 0, 0
    for n, (label, sym, grp) in enumerate(UNIVERSE):
        if got == 0 and streak >= 12:
            log("Yahoo earnings dates: twelve misses in a row and nothing received, so the rest are skipped.")
            status += [(l2, s2, g2, "SKIPPED", 0, "", "") for l2, s2, g2 in UNIVERSE[n:]]; break
        try:
            df = yf.Ticker(sym).get_earnings_dates(limit=60)
            if df is None or len(df) == 0:
                raise ValueError("no dates returned")
            cols = {str(c).lower(): c for c in df.columns}
            def col(*names):
                for k in names:
                    for lc, orig in cols.items():
                        if k in lc:
                            return orig
                return None
            ce, cr, cs = col("estimate"), col("reported"), col("surprise")
            mine = []
            for idx, r in df.iterrows():
                def val(c):
                    v = r.get(c) if c is not None else None
                    return "" if (v is None or v != v) else v
                mine.append((label, sym, grp, idx.strftime("%Y-%m-%d %H:%M %Z") if hasattr(idx, "strftime") else str(idx), val(ce), val(cr), val(cs)))
            mine.sort(key=lambda x: x[3]); rows += mine
            status.append((label, sym, grp, "ok", len(mine), mine[0][3][:10], mine[-1][3][:10])); got += 1; streak = 0
        except Exception as e:
            streak += 1
            status.append((label, sym, grp, "NOT FOUND: %s" % str(e)[:100], 0, "", ""))
        if (n + 1) % 40 == 0:
            log("Yahoo: %d of %d tickers done, %d with dates" % (n + 1, len(UNIVERSE), got))
            write_csv("yahoo_status.csv", hdr, status)
        time.sleep(0.6)
    write_csv("yahoo_earnings_dates.csv", ["label", "yahoo_symbol", "group", "earnings_datetime", "eps_estimate", "reported_eps", "surprise_pct"], rows)
    write_csv("yahoo_status.csv", hdr, status)
    log("Yahoo total: %d earnings dates for %d tickers" % (len(rows), got))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d equities, from %s." % (len(UNIVERSE), START))
    for name, fn in (("SEC", pull_edgar), ("Yahoo", pull_yahoo)):
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, e))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
