#!/usr/bin/env python3
"""
Price pull for the healthcare services return drivers study. Version 1.

Pulls daily prices from Yahoo Finance for the coverage universe and a set of benchmarks,
from 1/1/2015 to today. Public data only, no keys.

Outputs (folder "output"):
  prices_adj_close.csv   adjusted close (dividends and splits), dates down, tickers across
  prices_close.csv       unadjusted close
  prices_volume.csv      volume
  price_status.csv       one row per ticker: symbol used, result, first and last date, currency
  run_log.txt

Tickers are labelled the way they appear in your worksheet. Prices are in local currency.
Names that have been acquired or delisted are usually not on Yahoo and will show as not found.
"""
import csv, json, os, sys, time, datetime, urllib.request, urllib.parse, urllib.error

START = "2015-01-01"
OUT = "output"
BUDGET = 40 * 60          # seconds for the whole pull
T0 = time.time()
BROWSER = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"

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
    ('S&P 500', '^GSPC', 'BENCHMARK'),
    ('Russell 2000', '^RUT', 'BENCHMARK'),
    ('SPY', 'SPY', 'BENCHMARK'),
    ('IWM', 'IWM', 'BENCHMARK'),
    ('RSP', 'RSP', 'BENCHMARK'),
    ('XLV', 'XLV', 'BENCHMARK'),
    ('VHT', 'VHT', 'BENCHMARK'),
    ('IHF', 'IHF', 'BENCHMARK'),
    ('XHS', 'XHS', 'BENCHMARK'),
    ('IHI', 'IHI', 'BENCHMARK'),
    ('XBI', 'XBI', 'BENCHMARK'),
    ('IBB', 'IBB', 'BENCHMARK'),
    ('IGV', 'IGV', 'BENCHMARK'),
    ('MTUM', 'MTUM', 'BENCHMARK'),
    ('VLUE', 'VLUE', 'BENCHMARK'),
    ('QUAL', 'QUAL', 'BENCHMARK'),
    ('USMV', 'USMV', 'BENCHMARK'),
    ('IWF', 'IWF', 'BENCHMARK'),
    ('IWD', 'IWD', 'BENCHMARK'),
    ('TLT', 'TLT', 'BENCHMARK'),
    ('HYG', 'HYG', 'BENCHMARK'),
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


# ----------------------------------------------------------------------------- three ways to ask Yahoo
def parse_chart(text):
    """Returns (rows, currency). rows is a list of (date, close, adj_close, volume)."""
    j = json.loads(text)
    chart = j.get("chart") or {}
    if chart.get("error"):
        raise ValueError(str(chart["error"].get("description") or chart["error"])[:120])
    res = (chart.get("result") or [None])[0]
    if not res or not res.get("timestamp"):
        raise ValueError("no data returned")
    ts = res["timestamp"]; meta = res.get("meta") or {}; off = meta.get("gmtoffset") or 0
    q = (res.get("indicators", {}).get("quote") or [{}])[0]
    adj = (res.get("indicators", {}).get("adjclose") or [{}])[0].get("adjclose") or [None] * len(ts)
    close = q.get("close") or [None] * len(ts); vol = q.get("volume") or [None] * len(ts)
    rows = []
    for i, t in enumerate(ts):
        if close[i] is None:
            continue
        d = datetime.datetime.fromtimestamp(t + off, datetime.timezone.utc).strftime("%Y-%m-%d")
        rows.append((d, close[i], adj[i] if adj[i] is not None else close[i], vol[i]))
    return rows, meta.get("currency") or ""


def chart_url(sym):
    p1 = int(datetime.datetime.strptime(START, "%Y-%m-%d").replace(tzinfo=datetime.timezone.utc).timestamp())
    p2 = int(time.time()) + 86400
    return "https://query1.finance.yahoo.com/v8/finance/chart/%s?%s" % (
        urllib.parse.quote(sym), urllib.parse.urlencode({"period1": p1, "period2": p2, "interval": "1d", "events": "div,splits", "includeAdjustedClose": "true"}))


def via_yfinance(sym):
    import yfinance as yf
    tk = yf.Ticker(sym)
    df = tk.history(start=START, interval="1d", auto_adjust=False, actions=False)
    if df is None or len(df) == 0:
        raise ValueError("no data returned")
    cur = ""
    try:
        cur = (getattr(tk, "history_metadata", None) or {}).get("currency") or ""   # read from the same answer, no extra request
    except Exception:
        pass
    rows = []
    for idx, r in df.iterrows():
        c = r.get("Close")
        if c is None or c != c:
            continue
        a = r.get("Adj Close"); a = c if (a is None or a != a) else a
        v = r.get("Volume"); v = None if (v is None or v != v) else int(v)
        rows.append((idx.strftime("%Y-%m-%d"), float(c), float(a), v))
    if not rows:
        raise ValueError("no data returned")
    return rows, cur


def via_curl_cffi(sym):
    from curl_cffi import requests as creq
    r = creq.get(chart_url(sym), impersonate="chrome", timeout=30)
    if r.status_code != 200:
        raise ValueError("HTTP %s" % r.status_code)
    return parse_chart(r.text)


def via_urllib(sym):
    req = urllib.request.Request(chart_url(sym), headers={"User-Agent": BROWSER, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return parse_chart(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        raise ValueError("HTTP %s" % e.code)


METHODS = [("yfinance", via_yfinance), ("browser-style request", via_curl_cffi), ("plain request", via_urllib)]


def choose_method():
    probes = ["SPY", "UNH", "HCA"]
    for name, fn in METHODS:
        ok, last = 0, ""
        for s in probes:
            try:
                rows, _ = fn(s)
                ok += 1 if len(rows) > 200 else 0
            except Exception as e:
                last = str(e)[:140]
            time.sleep(1.0)
        log("Method check, %s: %d of %d test tickers came back%s" % (name, ok, len(probes), ("" if ok else " (%s)" % last)))
        if ok >= 2:
            return name, fn
    return None, None


def write_wide(name, data, labels):
    dates = sorted({d for s in data.values() for d in s})
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f); w.writerow(["date"] + labels)
        for d in dates:
            w.writerow([d] + [data[l].get(d, "") if l in data else "" for l in labels])
    return len(dates)


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d tickers, prices from %s." % (len(UNIVERSE), START))
    name, fn = choose_method()
    status, adj, close, vol = [], {}, {}, {}
    hdr = ["label", "yahoo_symbol", "group", "result", "days", "first_date", "last_date", "currency"]
    if fn is None:
        log("Yahoo did not answer by any of the three methods, so no prices were pulled. Send me this log.")
        status = [(l, s, g, "NOT TRIED", 0, "", "", "") for l, s, g in UNIVERSE]
    else:
        log("Using %s." % name)
        streak = 0
        for i, (label, sym, grp) in enumerate(UNIVERSE):
            if time.time() - T0 > BUDGET:
                status.append((label, sym, grp, "SKIPPED, time budget", 0, "", "", "")); continue
            try:
                rows, cur = fn(sym)
                adj[label] = {d: round(a, 6) for d, c, a, v in rows}
                close[label] = {d: round(c, 6) for d, c, a, v in rows}
                vol[label] = {d: (v if v is not None else "") for d, c, a, v in rows}
                status.append((label, sym, grp, "ok", len(rows), rows[0][0], rows[-1][0], cur)); streak = 0
            except Exception as e:
                msg = str(e)[:120]; streak += 1
                status.append((label, sym, grp, "NOT FOUND: %s" % msg, 0, "", "", ""))
                if streak >= 8:
                    log("Eight misses in a row at %s (%s). Pausing 60 seconds in case Yahoo is limiting requests." % (label, msg))
                    time.sleep(60); streak = 0
            if (i + 1) % 25 == 0:
                log("%d of %d done, %d with prices" % (i + 1, len(UNIVERSE), len(adj)))
                with open(os.path.join(OUT, "price_status.csv"), "w", newline="") as f:
                    w = csv.writer(f); w.writerow(hdr); w.writerows(status)
            time.sleep(0.6)
    with open(os.path.join(OUT, "price_status.csv"), "w", newline="") as f:
        w = csv.writer(f); w.writerow(hdr); w.writerows(status)
    labels = [l for l, s, g in UNIVERSE if l in adj]
    if labels:
        n = write_wide("prices_adj_close.csv", adj, labels); write_wide("prices_close.csv", close, labels); write_wide("prices_volume.csv", vol, labels)
        log("Wrote prices for %d of %d tickers across %d dates." % (len(labels), len(UNIVERSE), n))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
