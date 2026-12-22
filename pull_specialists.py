#!/usr/bin/env python3
"""
Specialist fund pull for the healthcare services return drivers study. Version 1.

Source: SEC Form 13F data sets only. Public, no keys.
For each quarter since 2015 the script reads every manager's reported holdings and works out how much of
each manager's portfolio sits in the names in the universe. Managers with a meaningful share there are
kept, with their position in each name. That lets the study follow the funds that concentrate on these
stocks, quarter by quarter.

A manager is kept for a quarter if at least 10% of its reported long stock value is in the universe and
it holds at least 8 of the names. Both figures are saved so the cut can be tightened later.

Outputs (folder "output"):
  specialist_positions.csv   one row per manager, name and quarter: shares and value
  specialist_managers.csv    one row per manager and quarter: share of portfolio in the universe, names held
  specialist_status.csv      one row per SEC file read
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
BUDGET_13F = 110 * 60
MIN_SHARE, MIN_NAMES = 0.10, 8

CUSIPS = {
    "00091E109": "ABSI US",
    "001744101": "AMN",
    "002824100": "ABT",
    "00288U106": "ABCL US",
    "00404A109": "ACHC",
    "00650F109": "ADPT US",
    "00653Q102": "AHCO US",
    "006739106": "ADUS",
    "006855100": "ADPT US",
    "00846U101": "A",
    "00857U107": "AGL US",
    "00857U206": "AGL US",
    "015271109": "ARE",
    "016255101": "ALGN US",
    "01625V104": "ALHC US",
    "01988P108": "MDRX",
    "02080L102": "TKNO US",
    "023436108": "AMED",
    "03044L105": "AMWL US",
    "03044L204": "AMWL US",
    "03073E105": "COR US",
    "036752103": "ELV US",
    "03763A207": "ASTH US",
    "038336103": "ATR US",
    "03980N107": "ARDT US",
    "05352A100": "AVTR US",
    "05356F105": "AVAH US",
    "05368M106": "CDMO",
    "071813109": "BAX",
    "075887109": "BDX",
    "090572207": "BIO",
    "09062W204": "BLFS US",
    "09073M104": "TECH US",
    "09075F107": "BNGO US",
    "09075F305": "BNGO US",
    "09075F404": "BNGO US",
    "10950A106": "BTSG US",
    "112463104": "BKD",
    "114340102": "AZTA US",
    "116794108": "BRKR",
    "12477X106": "CAI US",
    "125509109": "CI",
    "125523100": "CI",
    "126650100": "CVS",
    "138035100": "CGC US",
    "138035704": "CGC US",
    "140475203": "SNDA US",
    "14149Y108": "CAH",
    "14174T107": "CTRE",
    "142152107": "CAI US",
    "148806102": "CTLT",
    "15135B101": "CNC",
    "15687V109": "CERT US",
    "15870P109": "CSBR",
    "15870P307": "CSBR",
    "159864107": "CRL",
    "16359R103": "CHE",
    "16679L109": "CHWY US",
    "18914F103": "CLOV US",
    "192005106": "CDXS US",
    "203668108": "CYH",
    "20603L102": "CON US",
    "20848V105": "CCSI US",
    "21870Q105": "COR US",
    "221006109": "CRVL",
    "22587M106": "CRLBF US",
    "22717L101": "CRON",
    "229050208": "CYRX US",
    "229050307": "CYRX US",
    "23285D109": "CTKB US",
    "235851102": "DHR",
    "23918K108": "DVA",
    "24477E103": "DH US",
    "249030107": "XRAY US",
    "24906P109": "XRAY US",
    "252131107": "DXCM US",
    "256086109": "DCGO US",
    "26622P107": "DOCS US",
    "26745T101": "DYAI US",
    "28238P109": "EHTH",
    "28414H103": "ELAN",
    "29261A100": "EHC",
    "29332G102": "EHAB US",
    "29358P101": "ENSG",
    "29362U104": "ENTG US",
    "29415F104": "NVST US",
    "30050B101": "EVH US",
    "34965K107": "FTRE US",
    "358029106": "FMS",
    "38046W105": "GOCO US",
    "38046W204": "GOCO US",
    "38246G108": "GDRX US",
    "384747101": "GRAL US",
    "395330103": "GNLN US",
    "395330202": "GNLN US",
    "395330301": "GNLN US",
    "395330400": "GNLN US",
    "395330509": "GNLN US",
    "395330608": "GNLN US",
    "398182303": "AHR US",
    "39986L109": "GRWG US",
    "40145W101": "GRDN US",
    "40412C101": "HCA",
    "416906105": "HBIO",
    "416906204": "HBIO",
    "421906108": "HCSG",
    "421946104": "HR US",
    "42222N103": "HSTM",
    "42225T107": "HCAT US",
    "42226A107": "HQY",
    "42226K105": "HR US",
    "42250P103": "DOC",
    "433000106": "HIMS US",
    "433313103": "HNGE US",
    "444859102": "HUM",
    "44888K209": "HYFM US",
    "44888K407": "HYFM US",
    "45168D104": "IDXX",
    "452327109": "ILMN US",
    "45257F200": "IPA US",
    "45778V106": "INNV US",
    "45778V205": "INNV US",
    "45783Q100": "NOTV US",
    "45784A104": "INNV US",
    "46266C105": "IQV US",
    "47089W104": "JAN US",
    "471024109": "JAN US",
    "478160104": "JNJ",
    "47973J102": "JYNT US",
    "48213Y107": "JUSHF US",
    "504922105": "LH",
    "50540R409": "LH",
    "514766104": "LFCR US",
    "52178J105": "LFLY US",
    "52178J303": "LFLY US",
    "53216B104": "LFMD US",
    "53228F101": "LFST US",
    "550249106": "LMRI US",
    "56600D107": "MRVI US",
    "577933104": "MMS",
    "58155Q103": "MCK",
    "58463J304": "MPT US",
    "58502B106": "MD",
    "585055106": "MDT",
    "58506Q109": "MEDP",
    "58507V107": "MDLN US",
    "59064R109": "MLAB",
    "592688105": "MTD",
    "60783X104": "MODV US",
    "60855R100": "MOH US",
    "62548M209": "CTEV US",
    "635906100": "NHC",
    "63633D104": "NHI US",
    "63909J108": "NAUT US",
    "64049M209": "NEO",
    "65443P102": "MASS US",
    "67079U108": "NUTX US",
    "67079U207": "NUTX US",
    "67079U306": "NUTX US",
    "68170A108": "OMDA US",
    "681936100": "OHI",
    "68213N109": "OMCL",
    "68236X100": "STLN US",
    "68401U105": "OPRX US",
    "68401U204": "OPRX US",
    "68404L201": "OPCH US",
    "68617J100": "OGI US",
    "68620P101": "OGI US",
    "68620P705": "OGI US",
    "687793109": "OSCR US",
    "690732102": "OMI",
    "69344A719": "PINC",
    "69380Q107": "PACS US",
    "69404D108": "PACB US",
    "703395103": "PDCO US",
    "70805E109": "PNTG US",
    "714046109": "RVTY US",
    "71601V105": "WOOF US",
    "716382106": "PETS",
    "71639T106": "PETQ",
    "71742Q106": "PAHC",
    "71943U104": "DOC",
    "71944F106": "PHR US",
    "74051N102": "PINC",
    "74276R102": "PRVA US",
    "74340E103": "PGNY US",
    "74834L100": "DGX",
    "750491102": "RDNT US",
    "75340L104": "RPID US",
    "759916109": "RGEN",
    "78573L106": "SBRA",
    "806407102": "HSIC US",
    "808757108": "SCND US",
    "81578P106": "SEER US",
    "81619Q105": "SEM",
    "816307300": "SLQT US",
    "816307409": "SLQT US",
    "817565104": "SCI",
    "82003F101": "STSS US",
    "82003F200": "STSS US",
    "82003F309": "STSS US",
    "829214105": "SLP US",
    "82933R100": "OMIC US",
    "82933R308": "OMIC US",
    "858912108": "SRCL",
    "86881A100": "SGRY",
    "87918A105": "TDOC US",
    "88025U109": "TXG US",
    "88033G407": "THC",
    "883556102": "TMO",
    "88688T100": "TLRY US",
    "88688T209": "TLRY US",
    "898202106": "TRUP",
    "90337L108": "USPH",
    "91324P102": "UNH",
    "913903100": "UHS",
    "918194101": "WOOF US",
    "922475108": "VEEV US",
    "92276F100": "VTR",
    "931427108": "WBA",
    "941053100": "WCN",
    "94106B101": "WCN",
    "941848103": "WAT US",
    "946784105": "WAY US",
    "95040Q104": "WELL",
    "955306105": "WST US",
    "98888T107": "ZIMV US",
    "98978V103": "ZTS",
    "G0403H108": "AON",
    "G0408V102": "AON",
    "G21810109": "CLVT US",
    "G4705A100": "ICLR",
    "G5960L103": "MDT",
    "M7518J104": "ODD US",
    "T9224W109": "STVN US",
}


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


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start. %d CUSIPs for %d names." % (len(CUSIPS), len(set(CUSIPS.values()))))
    urls = links("https://www.sec.gov/data-research/sec-markets-data/form-13f-data-sets", r'href="([^"]*form13f[^"]*\.zip)"')
    def year_of(u):
        m = re.findall(r"(20\d\d)", u.rsplit("/", 1)[-1]); return int(m[-1]) if m else 0
    urls = sorted([u for u in urls if year_of(u) >= FROM_YEAR], key=lambda u: (year_of(u), u), reverse=True)
    log("Form 13F: %d quarterly files listed from %d" % (len(urls), FROM_YEAR))
    ph = ["period_of_report", "sec_file", "manager_cik", "manager", "label", "shares", "value_as_reported"]
    mh = ["period_of_report", "sec_file", "manager_cik", "manager", "share_of_portfolio_in_universe", "names_held", "value_in_universe_as_reported", "total_value_as_reported", "filing_date"]
    write_rows("specialist_positions.csv", ph, []); write_rows("specialist_managers.csv", mh, [])
    status, started = [], time.time()
    for u in urls:
        tag = u.rsplit("/", 1)[-1].replace(".zip", "")
        if time.time() - started > BUDGET_13F:
            status.append((tag, "SKIPPED, time budget", 0, 0)); continue
        raw, why = sec_get(u, timeout=600)
        if raw is None:
            status.append((tag, "NOT AVAILABLE: %s" % why, 0, 0)); continue
        try:
            z = zipfile.ZipFile(io.BytesIO(raw)); del raw
            sub, cov, info = member(z, "SUBMISSION"), member(z, "COVERPAGE"), member(z, "INFOTABLE")
            meta, name = {}, {}
            for r in csv.DictReader(io.TextIOWrapper(z.open(sub), encoding="utf-8", errors="replace"), delimiter="\t"):
                r = lower_keys(r); meta[r.get("accession_number")] = (r.get("cik", ""), r.get("periodofreport", ""), r.get("filing_date", ""))
            for r in csv.DictReader(io.TextIOWrapper(z.open(cov), encoding="utf-8", errors="replace"), delimiter="\t"):
                r = lower_keys(r); name[r.get("accession_number")] = r.get("filingmanager_name", "")
            tot, uni, pos = {}, {}, {}
            for r in csv.DictReader(io.TextIOWrapper(z.open(info), encoding="utf-8", errors="replace"), delimiter="\t"):
                r = lower_keys(r)
                if r.get("putcall") or r.get("sshprnamttype", "SH").upper() != "SH":
                    continue                                   # long stock positions only
                a = r.get("accession_number")
                try:
                    val = float(r.get("value") or 0); sh = float(r.get("sshprnamt") or 0)
                except ValueError:
                    continue
                tot[a] = tot.get(a, 0.0) + val
                lab = CUSIPS.get(r.get("cusip", "").upper())
                if lab:
                    uni[a] = uni.get(a, 0.0) + val
                    p = pos.setdefault(a, {}).setdefault(lab, [0.0, 0.0]); p[0] += sh; p[1] += val
            best = {}                                           # one filing per manager and quarter: the one with the largest reported value
            for a, t in tot.items():
                if a not in meta or t <= 0:
                    continue
                key = (meta[a][0], meta[a][1])
                if key not in best or t > tot[best[key]]:
                    best[key] = a
            prow, mrow = [], []
            for (cik, per), a in best.items():
                share = uni.get(a, 0.0) / tot[a]; held = len(pos.get(a, {}))
                if share >= MIN_SHARE and held >= MIN_NAMES:
                    mrow.append((per, tag, cik, name.get(a, ""), round(share, 4), held, uni.get(a, 0.0), tot[a], meta[a][2]))
                    prow += [(per, tag, cik, name.get(a, ""), lab, v[0], v[1]) for lab, v in sorted(pos[a].items())]
            write_rows("specialist_positions.csv", None, prow, mode="a"); write_rows("specialist_managers.csv", None, mrow, mode="a")
            status.append((tag, "ok", len(mrow), len(prow)))
            log("Form 13F %s: %d managers read, %d kept, %d positions" % (tag, len(best), len(mrow), len(prow)))
        except Exception as e:
            status.append((tag, "FAILED: %s" % str(e)[:100], 0, 0)); log("Form 13F %s FAILED: %s" % (tag, str(e)[:100]))
        write_rows("specialist_status.csv", ["sec_file", "result", "managers_kept", "positions"], status)
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
