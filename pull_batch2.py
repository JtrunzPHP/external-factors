#!/usr/bin/env python3
"""
Second batch of independent pulls for the healthcare services return drivers study. Version 1.

Run one part at a time:   python pull_batch2.py labor | macro | weather | cdc | contracts | headcount
Each part talks to a different site, so the six can run side by side.

  labor      Bureau of Labor Statistics. Jobs, hours and hourly pay by healthcare industry, hires, quits, layoffs and
             openings in health care, and consumer and producer prices for medical services, monthly since 2014.
  macro      FRED. About 90 broad economic and market series not pulled before: consumer, credit, housing, rates,
             inflation expectations, financial conditions, state unemployment.
  weather    NOAA. Daily temperature, rain and snow at the main airport or city station of 33 large metro areas since 2014.
  cdc        CDC and HHS. Weekly deaths by state since 2014 and hospital bed occupancy by state since 2020.
  contracts  USAspending. Federal contract dollars by month for the names that sell to the government.
  headcount  SEC EDGAR. The employee count each company gives in its 10-K, to measure hiring and cuts by company.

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
            h = {"User-Agent": CONTACT, "Accept-Encoding": "gzip"}; h.update(headers or {}); h = {k: v for k, v in h.items() if v is not None}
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



ANY = [{"User-Agent": None}, {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) research pull"}, {"User-Agent": "curl/8.5.0"}]


def http_any(url, **kw):
    """Tries more than one way of identifying the script, for sites that refuse some callers."""
    why = None
    for h in ANY:
        raw, why = http(url, headers=dict(kw.pop("headers", None) or {}, **h), tries=2, **kw)
        if raw is not None or (why or "").startswith("HTTP 404"):
            return raw, why
    return None, why


# ============================================================================= labor (BLS)
def bls_series():
    s = {}
    ind = [("00000000", "Total nonfarm"), ("05000000", "Total private"), ("65620000", "Health care"), ("65621000", "Ambulatory health care"), ("65621100", "Offices of physicians"), ("65621200", "Offices of dentists"),
           ("65621300", "Offices of other health practitioners"), ("65621400", "Outpatient care centers"), ("65621500", "Medical and diagnostic laboratories"), ("65621600", "Home health care services"),
           ("65621900", "Other ambulatory health care"), ("65622000", "Hospitals"), ("65623000", "Nursing and residential care"), ("65623100", "Nursing care facilities"), ("65623200", "Residential mental health facilities"),
           ("65623300", "Community care facilities for the elderly"), ("65624000", "Social assistance"), ("60541940", "Veterinary services"), ("60541700", "Scientific research and development services"),
           ("60561320", "Temporary help services"), ("32325400", "Pharmaceutical and medicine manufacturing"), ("31339100", "Medical equipment and supplies manufacturing"), ("55524100", "Insurance carriers")]
    for code, name in ind:
        for dt, what in (("01", "jobs, thousands"), ("02", "average weekly hours"), ("03", "average hourly pay, dollars")):
            s["CES%s%s" % (code, dt)] = "%s: %s" % (name, what)
    for code, name in (("620000", "Health care and social assistance"), ("000000", "Total nonfarm")):
        for el, what in (("JOL", "job openings, thousands"), ("HIL", "hires, thousands"), ("QUL", "quits, thousands"), ("LDL", "layoffs and discharges, thousands"), ("TSL", "total separations, thousands")):
            s["JTS%s000000000%s" % (code, el)] = "%s: %s" % (name, what)
    for sid, name in (("CUSR0000SA0", "CPI all items"), ("CUSR0000SA0L1E", "CPI less food and energy"), ("CUSR0000SAM", "CPI medical care"), ("CUSR0000SAM1", "CPI medical care commodities"), ("CUSR0000SAM2", "CPI medical care services"),
                      ("CUSR0000SEMC", "CPI professional services"), ("CUSR0000SEMC01", "CPI physicians' services"), ("CUSR0000SEMC02", "CPI dental services"), ("CUSR0000SEMD", "CPI hospital and related services"),
                      ("CUSR0000SEMD01", "CPI hospital services"), ("CUSR0000SEMD02", "CPI nursing homes and adult day services"), ("CUUR0000SEME", "CPI health insurance"), ("CUSR0000SEMF01", "CPI prescription drugs"),
                      ("CUUR0000SS62053", "CPI veterinarian services"), ("CUUR0000SEGD04", "CPI funeral expenses"),
                      ("PCU622110622110", "PPI general medical and surgical hospitals"), ("PCU621111621111", "PPI offices of physicians"), ("PCU623110623110", "PPI nursing care facilities"), ("PCU621610621610", "PPI home health care services"),
                      ("PCU621511621511", "PPI medical laboratories"), ("PCU621512621512", "PPI diagnostic imaging centers"), ("PCU621210621210", "PPI offices of dentists"), ("PCU621492621492", "PPI kidney dialysis centers"),
                      ("PCU621493621493", "PPI freestanding surgical and emergency centers"), ("PCU621991621991", "PPI blood and organ banks"), ("PCU524114524114", "PPI direct health and medical insurance carriers"),
                      ("PCU446110446110", "PPI pharmacies and drug stores"), ("PCU424210424210", "PPI drug wholesalers"), ("PCU325412325412", "PPI pharmaceutical preparation manufacturing"),
                      ("PCU339112339112", "PPI surgical and medical instrument manufacturing"), ("PCU541940541940", "PPI veterinary services"), ("PCU561320561320", "PPI temporary help services")):
        s[sid] = name
    return s


def part_labor():
    ser = bls_series(); ids = list(ser); got = {}; year = datetime.date.today().year
    write_rows("bls_series_long.csv", ["series_id", "description", "date", "value"], [])
    for a, b in ((2014, 2023), (2024, year)):
        for k in range(0, len(ids), 25):
            chunk = ids[k:k + 25]
            raw, why = http("https://api.bls.gov/publicAPI/v2/timeseries/data/", headers={"Content-Type": "application/json"}, data=json.dumps({"seriesid": chunk, "startyear": str(a), "endyear": str(b)}).encode("utf-8"), pause=2.0)
            if raw is None:
                log("Request for %d series, %d to %d FAILED: %s" % (len(chunk), a, b, why)); continue
            ans = json.loads(raw.decode("utf-8"))
            if ans.get("status") != "REQUEST_SUCCEEDED":
                log("The site answered %s for %d to %d: %s" % (ans.get("status"), a, b, " | ".join(ans.get("message") or [])[:300]))
            rows = []
            for s in (ans.get("Results") or {}).get("series") or []:
                sid = s.get("seriesID")
                for d in s.get("data") or []:
                    p = d.get("period", "")
                    if p.startswith("M") and p != "M13":
                        rows.append((sid, ser.get(sid, ""), "%s-%s-01" % (d.get("year"), p[1:]), d.get("value")))
                got[sid] = got.get(sid, 0) + len(s.get("data") or [])
            write_rows("bls_series_long.csv", None, rows, mode="a")
    write_rows("bls_series_status.csv", ["series_id", "description", "result", "observations"], [(i, ser[i], "ok" if got.get(i) else "NO DATA RETURNED", got.get(i, 0)) for i in ids])
    log("Total: %d of %d series returned data." % (sum(1 for i in ids if got.get(i)), len(ids)))


# ============================================================================= macro (FRED)
FRED = """CPILFESL PCEPI PCEPILFE PCE DSPIC96 PSAVERT RSAFS RSHPCS UMCSENT INDPRO TCU HOUST PERMIT CSUSHPISA MORTGAGE30US FEDFUNDS DGS1MO DGS3MO DGS5 DGS30 T10Y3M T5YIE T10YIE DFII10
BAMLH0A3HYC BAMLC0A4CBBB NFCI STLFSI4 SOFR WALCL M2SL TOTALSL DRCCLACBS DRSFRMACBS BUSLOANS DCOILWTICO GASREGW DHHNGSP PPIACO GDPC1 A191RL1Q225SBEA GDPNOW SAHMREALTIME CCSA IC4WSA CIVPART LNS12300060
AWHAETP ECIALLCIV OPHNFB ULCNFB SP500 NASDAQCOM DJIA RVXCLS DEXUSEU DEXJPUS DEXCHUS USREC POPTHM TXUR FLUR CAUR NYUR PAUR OHUR ILUR TNUR GAUR NCUR AZUR NVUR
DHLCRC1Q027SBEA REV621ALLEST144QNSA REV622ALLEST144QNSA REV623ALLEST144QNSA REV6211ALLEST144QNSA REV6214ALLEST144QNSA REV6215ALLEST144QNSA REV6216ALLEST144QNSA
JTSLDL JTSQUL JTSHIL TEMPHELPS CES6562000001 USINFO CUSR0000SAM2 WPU0638 PCU325412325412 HLTHSCPCHCSA EXPGS IMPGS BOPGSTB TOTBKCR DPSACBW027SBOG H8B1023NCBCMG""".split()


def part_macro():
    write_rows("fred_series_long.csv", ["series_id", "date", "value"], []); status = []
    for n, sid in enumerate(FRED):
        raw, why = http_any("https://fred.stlouisfed.org/graph/fredgraph.csv?" + urllib.parse.urlencode({"id": sid, "cosd": "2014-01-01"}), pause=0.6)
        rows = []
        if raw is not None:
            for r in list(csv.reader(io.StringIO(raw.decode("utf-8", errors="replace"))))[1:]:
                if len(r) >= 2 and re.match(r"\d{4}-\d\d-\d\d", r[0]) and r[1] not in ("", "."):
                    rows.append((sid, r[0], r[1]))
        write_rows("fred_series_long.csv", None, rows, mode="a")
        status.append((sid, "ok" if rows else "NO DATA: %s" % (why or "empty file"), len(rows), rows[0][1] if rows else "", rows[-1][1] if rows else ""))
        if (n + 1) % 25 == 0:
            log("%d of %d series requested, %d with data" % (n + 1, len(FRED), sum(1 for s in status if s[1] == "ok")))
    write_rows("fred_series_status.csv", ["series_id", "result", "observations", "first_date", "last_date"], status)
    log("Total: %d of %d series returned data." % (sum(1 for s in status if s[1] == "ok"), len(FRED)))


# ============================================================================= weather (NOAA)
STATIONS = [("USW00094728", "New York", "NY"), ("USW00014739", "Boston", "MA"), ("USW00013739", "Philadelphia", "PA"), ("USW00013743", "Washington", "DC"), ("USW00093721", "Baltimore", "MD"), ("USW00013881", "Charlotte", "NC"),
            ("USW00013874", "Atlanta", "GA"), ("USW00012839", "Miami", "FL"), ("USW00012842", "Tampa", "FL"), ("USW00012815", "Orlando", "FL"), ("USW00013897", "Nashville", "TN"), ("USW00012916", "New Orleans", "LA"),
            ("USW00012960", "Houston", "TX"), ("USW00003927", "Dallas", "TX"), ("USW00012921", "San Antonio", "TX"), ("USW00013904", "Austin", "TX"), ("USW00094846", "Chicago", "IL"), ("USW00094847", "Detroit", "MI"),
            ("USW00014820", "Cleveland", "OH"), ("USW00014821", "Columbus", "OH"), ("USW00014922", "Minneapolis", "MN"), ("USW00013994", "St. Louis", "MO"), ("USW00003947", "Kansas City", "MO"), ("USW00003017", "Denver", "CO"),
            ("USW00023183", "Phoenix", "AZ"), ("USW00023169", "Las Vegas", "NV"), ("USW00024127", "Salt Lake City", "UT"), ("USW00023174", "Los Angeles", "CA"), ("USW00023188", "San Diego", "CA"), ("USW00023234", "San Francisco", "CA"),
            ("USW00024233", "Seattle", "WA"), ("USW00024229", "Portland", "OR"), ("USW00013880", "Charleston", "SC")]


def part_weather():
    end = datetime.date.today().isoformat(); status = []
    write_rows("weather_daily.csv", ["station", "city", "state", "date", "tavg_f", "tmax_f", "tmin_f", "precipitation_in", "snow_in"], [])
    for sid, city, st in STATIONS:
        q = {"dataset": "daily-summaries", "stations": sid, "startDate": "2014-01-01", "endDate": end, "dataTypes": "TAVG,TMAX,TMIN,PRCP,SNOW", "format": "csv", "units": "standard"}
        raw, why = http_any("https://www.ncei.noaa.gov/access/services/data/v1?" + urllib.parse.urlencode(q), pause=1.0, timeout=180)
        rows = []
        if raw is not None:
            rdr = csv.DictReader(io.StringIO(raw.decode("utf-8", errors="replace")))
            for r in rdr:
                r = {(k or "").strip().upper(): (v or "").strip() for k, v in r.items()}
                if r.get("DATE"):
                    rows.append((sid, city, st, r["DATE"], r.get("TAVG", ""), r.get("TMAX", ""), r.get("TMIN", ""), r.get("PRCP", ""), r.get("SNOW", "")))
        write_rows("weather_daily.csv", None, rows, mode="a")
        status.append((sid, city, st, "ok" if rows else "NO DATA: %s" % (why or "empty answer"), len(rows)))
    write_rows("weather_status.csv", ["station", "city", "state", "result", "days"], status)
    log("Total: %d of %d stations returned data." % (sum(1 for s in status if s[3] == "ok"), len(STATIONS)))


# ============================================================================= cdc (CDC and HHS open data)
SETS = [("data.cdc.gov", "3yf8-kanr", "Weekly deaths by state and cause, 2014 to 2019", None), ("data.cdc.gov", "muzy-jte6", "Weekly deaths by state and cause, 2020 to 2023", None),
        ("data.cdc.gov", "r8kw-7aab", "Provisional death counts by week and state", None), ("data.cdc.gov", "ua7e-t2fy", "Weekly hospital respiratory data by state", None),
        ("healthdata.gov", "g62h-syeh", "Hospital capacity by state, daily, 2020 to 2024", "date,state,inpatient_beds,inpatient_beds_used,inpatient_beds_used_covid")]


def part_cdc():
    status = []
    for host, sid, name, select in SETS:
        n, off, header_done, sel = 0, 0, False, select
        path = os.path.join(OUT, "cdc_%s.csv" % sid.replace("-", "_"))
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            while True:
                q = {"$limit": 50000, "$offset": off, "$order": ":id"}
                if sel:
                    q["$select"] = sel
                raw, why = http("https://%s/resource/%s.csv?%s" % (host, sid, urllib.parse.urlencode(q)), pause=1.0, timeout=300, tries=3)
                if raw is None and sel:
                    log("%s: the short column list was refused (%s). Reading all columns." % (sid, why)); sel = None; continue
                if raw is None:
                    status.append((sid, name, "FAILED: %s" % why, n)); break
                rows = list(csv.reader(io.StringIO(raw.decode("utf-8", errors="replace"))))
                if not header_done and rows:
                    w.writerow(rows[0]); header_done = True
                w.writerows(rows[1:]); n += len(rows) - 1; off += 50000
                if len(rows) - 1 < 50000:
                    status.append((sid, name, "ok", n)); break
        log("%s (%s): %d rows" % (name, sid, n))
    write_rows("cdc_status.csv", ["dataset", "description", "result", "rows"], status)


# ============================================================================= contracts (USAspending)
VENDORS = [("MMS", "MAXIMUS"), ("CRVL US", "CORVEL"), ("HUM", "HUMANA"), ("CNC", "HEALTH NET FEDERAL"), ("CNC", "CENTENE"), ("UNH", "OPTUM"), ("UNH", "UNITEDHEALTH"), ("CVS", "AETNA"), ("CVS", "CAREMARK"), ("CI", "EXPRESS SCRIPTS"),
           ("CI", "CIGNA"), ("ELV", "ANTHEM"), ("ELV", "CARELON"), ("MCK", "MCKESSON"), ("CAH", "CARDINAL HEALTH"), ("COR US", "AMERISOURCEBERGEN"), ("COR US", "CENCORA"), ("MDLN US", "MEDLINE"), ("HSIC", "HENRY SCHEIN"),
           ("LH", "LABORATORY CORPORATION OF AMERICA"), ("DGX", "QUEST DIAGNOSTICS"), ("TMO", "THERMO FISHER"), ("TMO", "FISHER SCIENTIFIC"), ("TMO", "LIFE TECHNOLOGIES"), ("DHR", "BECKMAN COULTER"), ("DHR", "CEPHEID"),
           ("DHR", "LEICA MICROSYSTEMS"), ("A", "AGILENT"), ("WAT", "WATERS TECHNOLOGIES"), ("BRKR", "BRUKER"), ("ILMN", "ILLUMINA"), ("RVTY US", "PERKINELMER"), ("RVTY US", "REVVITY"), ("BIO", "BIO-RAD"), ("MTD", "METTLER-TOLEDO"),
           ("AVTR", "VWR"), ("CRL", "CHARLES RIVER LABORATORIES"), ("IQV", "IQVIA"), ("ICLR", "ICON CLINICAL"), ("DVA", "DAVITA"), ("FMS", "FRESENIUS"), ("AMN", "AMN HEALTHCARE"), ("TDOC", "TELADOC"), ("MDT", "MEDTRONIC"),
           ("BAX", "BAXTER HEALTHCARE"), ("BDX", "BECTON DICKINSON"), ("ABT", "ABBOTT LABORATORIES"), ("CON US", "CONCENTRA"), ("OPCH", "OPTION CARE"), ("BTSG US", "PHARMERICA"), ("UHS", "UNIVERSAL HEALTH SERVICES"),
           ("EHC", "ENCOMPASS HEALTH"), ("IDXX", "IDEXX"), ("ZTS", "ZOETIS"), ("OMCL", "OMNICELL"), ("HQY", "HEALTHEQUITY"), ("WST", "WEST PHARMACEUTICAL"), ("TECH", "BIO-TECHNE"), ("RGEN", "REPLIGEN"), ("PACB", "PACIFIC BIOSCIENCES"),
           ("TXG US", "10X GENOMICS"), ("MASS US", "908 DEVICES"), ("ABCL US", "ABCELLERA"), ("NEO", "NEOGENOMICS"), ("AZTA", "AZENTA"), ("HCA", "HCA HEALTHCARE"), ("ACHC", "ACADIA HEALTHCARE"), ("SCI", "SERVICE CORPORATION INTERNATIONAL")]


def part_contracts():
    end = datetime.date.today().isoformat(); rows, status = [], []
    for label, text in VENDORS:
        body = {"group": "month", "filters": {"time_period": [{"start_date": "2013-10-01", "end_date": end}], "recipient_search_text": [text], "award_type_codes": ["A", "B", "C", "D"]}}
        raw, why = http("https://api.usaspending.gov/api/v2/search/spending_over_time/", headers={"Content-Type": "application/json"}, data=json.dumps(body).encode("utf-8"), pause=1.0, timeout=180, tries=3)
        if raw is None:
            status.append((label, text, "FAILED: %s" % why, 0, 0)); continue
        res = json.loads(raw.decode("utf-8")).get("results") or []; tot = 0.0
        for r in res:
            tp = r.get("time_period") or {}
            try:
                fy, fm = int(tp.get("fiscal_year")), int(tp.get("month")); amt = float(r.get("aggregated_amount") or 0)
            except (TypeError, ValueError):
                continue
            cal_m = (fm + 8) % 12 + 1; cal_y = fy - 1 if fm <= 3 else fy                # the federal fiscal year starts in October
            rows.append((label, text, fy, fm, "%04d-%02d-01" % (cal_y, cal_m), round(amt, 2))); tot += amt
        status.append((label, text, "ok", len(res), round(tot)))
    write_rows("contracts_monthly.csv", ["label", "search_text", "fiscal_year", "fiscal_month", "calendar_month", "contract_dollars_obligated"], rows)
    write_rows("contracts_status.csv", ["label", "search_text", "result", "months", "total_dollars"], status)
    log("Total: %d of %d searches returned data." % (sum(1 for s in status if s[2] == "ok" and s[3]), len(VENDORS)))


# ============================================================================= headcount (SEC)
EMP1 = re.compile(r"(?:approximately|about|over|more than|nearly|had|have|employed|employs|employ|of|totaled|was|were)\s+([\d,]{3,9})\s+(?:full[- ]time\s+(?:equivalent\s+)?|total\s+|active\s+|regular\s+|dedicated\s+)?(?:and part[- ]time\s+)?(employees|team members|associates|colleagues|teammates|caregivers|people|staff members|workers|individuals)", re.I)
BAD = re.compile(r"client|customer|member|covered|patient|employer|plan participant|subscriber|consumer|user", re.I)


def to_text(raw):
    t = raw.decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<ix:header.*?</ix:header>", " ", t)
    t = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", t)
    t = html_unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return re.sub(r"\s+", " ", t)


def html_unescape(t):
    import html
    return html.unescape(t)


def employees(text):
    """Candidate employee counts with the words around them. The chosen one is the largest figure stated about the company itself."""
    cands = []
    for m in EMP1.finditer(text[:int(len(text) * 0.6)]):
        try:
            n = int(m.group(1).replace(",", ""))
        except ValueError:
            continue
        if n < 20 or n > 3000000 or (1990 <= n <= 2035 and "," not in m.group(1)):
            continue
        ctx = text[max(0, m.start() - 140):m.end() + 60]; before = text[max(0, m.start() - 140):m.start()].lower()
        own = bool(re.search(r"\b(we|our|the company|us)\b", before)) and not BAD.search(text[m.start():m.end() + 40])
        cands.append((n, own, ctx))
    own = [c for c in cands if c[1]]
    best = max(own, key=lambda c: c[0])[0] if own else ""
    return best, cands[:6]


def part_headcount():
    tick = sec_tickers(); status, done, started = [], 0, time.time()
    write_rows("headcount.csv", ["label", "group", "filing_date", "period", "accession", "employees_chosen", "candidates_found", "candidates"], [])
    for n, (label, grp) in enumerate(UNIVERSE):
        if us_symbol(label) not in tick:
            status.append((label, "", "NOT FOUND in the SEC ticker list")); continue
        cik = tick[us_symbol(label)][0]
        sub, why = http("https://data.sec.gov/submissions/CIK%010d.json" % cik, pause=0.13)
        if sub is None:
            status.append((label, "", "FILING LIST FAILED: %s" % why)); continue
        sub = json.loads(sub.decode("utf-8")); blocks = [(sub.get("filings") or {}).get("recent") or {}]
        for extra in (sub.get("filings") or {}).get("files") or []:
            if (extra.get("filingTo") or "9999") >= "2014-01-01":
                raw, why = http("https://data.sec.gov/submissions/%s" % extra.get("name"), pause=0.13)
                if raw is not None:
                    blocks.append(json.loads(raw.decode("utf-8")))
        fl = set()
        for b in blocks:
            forms = b.get("form") or []
            for i, form in enumerate(forms):
                if form == "10-K" and (b.get("filingDate") or [""] * len(forms))[i] >= "2014-01-01":
                    fl.add(((b.get("filingDate"))[i], (b.get("reportDate") or [""] * len(forms))[i], (b.get("accessionNumber"))[i], (b.get("primaryDocument") or [""] * len(forms))[i]))
        rows = []
        for fdate, period, acc, doc in sorted(fl):
            if time.time() - started > BUDGET or not doc:
                status.append((label, fdate, "SKIPPED")); continue
            raw, why = http("https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-", ""), doc), pause=0.13, timeout=180)
            if raw is None:
                status.append((label, fdate, "NOT READ: %s" % why)); continue
            try:
                best, cands = employees(to_text(raw))
                rows.append((label, grp, fdate, period, acc, best, len(cands), " || ".join("%d%s: %s" % (c[0], "" if c[1] else " (not the company)", c[2][:200]) for c in cands)))
                status.append((label, fdate, "ok" if best != "" else "NO COUNT FOUND")); done += 1
            except Exception as e:
                status.append((label, fdate, "FAILED: %s" % str(e)[:100]))
        write_rows("headcount.csv", None, rows, mode="a")
        if (n + 1) % 30 == 0:
            log("%d of %d names done, %d annual reports read" % (n + 1, len(UNIVERSE), done))
    write_rows("headcount_status.csv", ["label", "filing_date", "result"], status)
    log("Total: %d annual reports read, %d with an employee count." % (done, sum(1 for s in status if s[2] == "ok")))


PARTS = {"labor": part_labor, "macro": part_macro, "weather": part_weather, "cdc": part_cdc, "contracts": part_contracts, "headcount": part_headcount}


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
