#!/usr/bin/env python3
"""
Analyst pull for the healthcare services return drivers study. Version 1.

Source: Yahoo Finance through the yfinance library. Public, no keys.
  1. History: every analyst rating change Yahoo lists for each name (firm, old and new rating, date,
     and price target change where Yahoo carries it).
  2. Snapshot of today: rating counts, price target summary, and the consensus EPS estimate, its
     trend over the last 90 days and the count of up and down revisions.

The snapshot only shows today's picture. Run weekly, the snapshots add up to a history that
cannot be bought back later, which is why the workflow is also set to run every Monday.

Outputs (folder "output"):
  analyst_rating_changes.csv       history of rating changes
  snapshot_recommendations.csv     rating counts by month
  snapshot_price_targets.csv       current, low, high, mean and median price target
  snapshot_earnings_estimate.csv   consensus EPS by period
  snapshot_eps_trend.csv           consensus EPS today and 7, 30, 60 and 90 days ago
  snapshot_eps_revisions.csv       count of up and down revisions
  analyst_status.csv, run_log.txt
"""
import csv, os, sys, time, datetime

OUT = "output"
T0 = time.time()
BUDGET = 45 * 60
TODAY = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")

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


def frame_rows(df, label, sym, grp):
    """Turns whatever table Yahoo returns into rows of plain values, keeping its own column names."""
    if df is None or len(df) == 0:
        return [], []
    d = df.reset_index()
    cols = [str(c) for c in d.columns]
    rows = []
    for rec in d.itertuples(index=False):
        vals = []
        for v in rec:
            if hasattr(v, "strftime"):
                v = v.strftime("%Y-%m-%d")
            elif v is None or v != v:
                v = ""
            vals.append(v)
        rows.append([label, sym, grp] + vals)
    return cols, rows


class Table:
    def __init__(self, name, stamp):
        self.name, self.stamp, self.cols, self.rows = name, stamp, [], []
    def add(self, cols, rows):
        if not rows:
            return
        for c in cols:
            if c not in self.cols:
                self.cols.append(c)
        for r in rows:
            self.rows.append((r[:3], dict(zip(cols, r[3:]))))
    def write(self):
        head = (["snapshot_date"] if self.stamp else []) + ["label", "yahoo_symbol", "group"] + self.cols
        with open(os.path.join(OUT, self.name), "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f); w.writerow(head)
            for base, rec in self.rows:
                w.writerow(([TODAY] if self.stamp else []) + base + [rec.get(c, "") for c in self.cols])


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d equities." % len(UNIVERSE))
    try:
        import yfinance as yf
    except Exception as e:
        log("The yfinance library is not available (%s). Nothing pulled." % str(e)[:100]); return 0
    T = {"hist": Table("analyst_rating_changes.csv", False), "rec": Table("snapshot_recommendations.csv", True), "pt": Table("snapshot_price_targets.csv", True),
         "est": Table("snapshot_earnings_estimate.csv", True), "trend": Table("snapshot_eps_trend.csv", True), "rev": Table("snapshot_eps_revisions.csv", True)}
    status, streak, got = [], 0, 0
    for n, (label, sym, grp) in enumerate(UNIVERSE):
        if time.time() - T0 > BUDGET:
            status.append((label, sym, grp, "SKIPPED, time budget", 0, "", "")); continue
        if got == 0 and streak >= 12:
            status.append((label, sym, grp, "SKIPPED after repeated failures", 0, "", "")); continue
        tk = yf.Ticker(sym); found = []; n_hist = 0; first = last = ""
        try:
            h = tk.upgrades_downgrades
            cols, rows = frame_rows(h, label, sym, grp)
            T["hist"].add(cols, rows); n_hist = len(rows)
            if rows:
                dates = sorted(str(r[3]) for r in rows); first, last = dates[0], dates[-1]; found.append("rating changes")
        except Exception as e:
            pass
        time.sleep(0.4)
        for key, attr in (("rec", "recommendations"), ("est", "earnings_estimate"), ("trend", "eps_trend"), ("rev", "eps_revisions")):
            try:
                cols, rows = frame_rows(getattr(tk, attr), label, sym, grp)
                T[key].add(cols, rows)
                if rows:
                    found.append(attr)
            except Exception:
                pass
            time.sleep(0.3)
        try:
            pt = tk.analyst_price_targets
            if isinstance(pt, dict) and any(v is not None for v in pt.values()):
                keys = sorted(pt)
                T["pt"].add(keys, [[label, sym, grp] + [("" if pt[k] is None else pt[k]) for k in keys]]); found.append("price targets")
        except Exception:
            pass
        if found:
            got += 1; streak = 0
            status.append((label, sym, grp, "ok: " + ", ".join(found), n_hist, first, last))
        else:
            streak += 1
            status.append((label, sym, grp, "NOTHING RETURNED", 0, "", ""))
        if (n + 1) % 25 == 0:
            log("%d of %d names done, %d with data, %d rating changes so far" % (n + 1, len(UNIVERSE), got, len(T["hist"].rows)))
            for t in T.values():
                t.write()
        time.sleep(0.4)
    for t in T.values():
        t.write()
    with open(os.path.join(OUT, "analyst_status.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["label", "yahoo_symbol", "group", "result", "rating_changes", "first_date", "last_date"]); w.writerows(status)
    log("Total: %d of %d names with data, %d rating changes." % (got, len(UNIVERSE), len(T["hist"].rows)))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
