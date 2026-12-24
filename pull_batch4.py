"""Batch 4: two things from SEC filings that the study still lacks.
Parts: (1) the list of 8-K filings made under Regulation FD or Other Events and the list of annual reports, (2) the sentences in those 8-Ks that mention an investor day,
a conference presentation or a guidance update, which gives a dated history of company events, (3) the lines in every annual report that give payor mix
(Medicare, Medicaid, commercial) or customer concentration, so policy events can be weighted by each company's real exposure.
Each part writes its own file and a line in out/run_log.txt, and a failure in one part does not stop the others."""
import os, re, csv, json, time, html, gzip, traceback
import requests
import pandas as pd

TICKERS = ['A', 'ABCL', 'ABSI', 'ABT', 'ACHC', 'ADPT', 'ADUS', 'AGL', 'AHCO', 'AHR', 'ALGN', 'ALHC', 'AMN', 'AMWL', 'AON', 'ARDT', 'ARE', 'ASTH', 'ATR', 'AVAH', 'AVTR', 'AZTA', 'BAX', 'BDX', 'BIO', 'BKD', 'BNGO', 'BRKR', 'BTSG', 'CAH', 'CCSI', 'CDXS', 'CERT', 'CHE', 'CHWY', 'CI', 'CLOV', 'CLVT', 'CNC', 'CON', 'COR', 'CRL', 'CRVL', 'CSBR', 'CTEV', 'CTKB', 'CTRE', 'CVS', 'CYH', 'CYRX', 'DCGO', 'DGX', 'DH', 'DHR', 'DOC', 'DOCS', 'DVA', 'DXCM', 'DYAI', 'EHC', 'EHTH', 'ELAN', 'ELV', 'ENSG', 'ENTG', 'EVH', 'FMS', 'FTRE', 'GDRX', 'GRAL', 'GRDN', 'HBIO', 'HCA', 'HCAT', 'HCSG', 'HIMS', 'HQY', 'HR', 'HSIC', 'HSTM', 'HUM', 'ICLR', 'IDXX', 'ILMN', 'INNV', 'IQV', 'JNJ', 'JYNT', 'LFCR', 'LFMD', 'LFST', 'LH', 'MASS', 'MCK', 'MD', 'MDRX', 'MDT', 'MEDP', 'MLAB', 'MMS', 'MOH', 'MPT', 'MRVI', 'MTD', 'NAUT', 'NEO', 'NHC', 'NHI', 'NUTX', 'NVST', 'ODD', 'OHI', 'OMCL', 'OPCH', 'OPRX', 'OSCR', 'PACB', 'PACS', 'PAHC', 'PETS', 'PGNY', 'PHR', 'PNTG', 'PRVA', 'RDNT', 'RGEN', 'RVTY', 'SBRA', 'SCI', 'SCND', 'SEER', 'SGRY', 'SLQT', 'SNDA', 'STLN', 'STVN', 'TDOC', 'THC', 'TKNO', 'TMO', 'TRUP', 'TXG', 'UHS', 'UNH', 'USPH', 'VEEV', 'VTR', 'WAT', 'WAY', 'WCN', 'WELL', 'WOOF', 'WST', 'XRAY', 'ZTS']
UA = {"User-Agent": os.environ.get("SEC_USER_AGENT", "Parkman Healthcare Partners research jtrunz@parkmanhp.com"), "Accept-Encoding": "gzip, deflate"}
OUT = "out"; os.makedirs(OUT, exist_ok=True)
T0 = time.time(); LOGF = open(os.path.join(OUT, "run_log.txt"), "w")
def log(*a):
    s = "[%6.0fs] " % (time.time() - T0) + " ".join(str(x) for x in a); print(s, flush=True); LOGF.write(s + "\n"); LOGF.flush()
def get(url, headers=None, params=None, tries=4, pause=0.13, timeout=90):
    last = None
    for k in range(tries):
        try:
            r = requests.get(url, headers=headers or UA, params=params, timeout=timeout)
            if r.status_code == 200: time.sleep(pause); return r
            last = "status %s" % r.status_code
            if r.status_code in (403, 429): time.sleep(8 + 6 * k)
            elif r.status_code == 404: return None
        except Exception as e: last = repr(e)[:120]
        time.sleep(1.5 * (k + 1))
    log("  gave up on", url[:110], last); return None
def part(name):
    def deco(fn):
        log("START", name)
        try: fn(); log("DONE ", name)
        except Exception as e: log("FAILED", name, repr(e)[:300]); log(traceback.format_exc()[-900:])
    return deco

# ---------------------------------------------------------------- SEC: company list and filing lists
CIK = {}
@part("SEC company list")
def _():
    r = get("https://www.sec.gov/files/company_tickers.json"); m = {v["ticker"].upper(): int(v["cik_str"]) for v in r.json().values()}
    for t in TICKERS:
        for cand in (t, t.replace(".", "-"), t.replace("/", "-")):
            if cand.upper() in m: CIK[t] = m[cand.upper()]; break
    log("  tickers", len(TICKERS), "matched to a CIK", len(CIK), "| not matched:", ",".join(sorted(set(TICKERS) - set(CIK)))[:300])
def filings_for(cik):
    rows = []; r = get("https://data.sec.gov/submissions/CIK%010d.json" % cik)
    if r is None: return rows
    j = r.json(); blocks = [j.get("filings", {}).get("recent", {})]
    for f in j.get("filings", {}).get("files", []):
        rr = get("https://data.sec.gov/submissions/" + f["name"])
        if rr is not None: blocks.append(rr.json())
    for b in blocks:
        n = len(b.get("accessionNumber", []))
        for i in range(n): rows.append(dict(form=b["form"][i], filing_date=b["filingDate"][i], accepted=b.get("acceptanceDateTime", [""] * n)[i], accession=b["accessionNumber"][i], primary=b.get("primaryDocument", [""] * n)[i], items=b.get("items", [""] * n)[i]))
    return rows
@part("1: filing lists (8-Ks under Regulation FD or Other Events, and annual reports)")
def _():
    k8 = []; k10 = []
    for t, cik in sorted(CIK.items()):
        for f in filings_for(cik):
            if f["filing_date"] < "2015-01-01": continue
            it = str(f.get("items") or "")
            if f["form"] in ("8-K", "8-K/A") and ("7.01" in it or "8.01" in it) and "2.02" not in it: k8.append(dict(ticker=t, cik=cik, **f))
            elif f["form"] in ("10-K", "10-K405", "10-KT"): k10.append(dict(ticker=t, cik=cik, **f))
    pd.DataFrame(k8).to_csv(os.path.join(OUT, "event_8k_list.csv"), index=False); pd.DataFrame(k10).to_csv(os.path.join(OUT, "annual_report_list.csv"), index=False)
    log("  8-Ks under items 7.01 or 8.01:", len(k8), "| annual reports:", len(k10), "| names", len(set(x["ticker"] for x in k8)))

# ---------------------------------------------------------------- text helpers
def html_text_lines(h):
    h = re.sub(r"(?is)<(script|style).*?</\1>", " ", h); h = re.sub(r"(?i)</t[dh]>", " | ", h); h = re.sub(r"(?i)</tr>|<br\s*/?>|</p>|</div>|</li>|</h\d>", "\n", h); h = re.sub(r"(?s)<[^>]+>", " ", h); h = html.unescape(h).replace("\xa0", " ")
    out = []
    for x in h.split("\n"):
        x = re.sub(r"(\s*\|\s*)+", " | ", re.sub(r"\s+", " ", x)).strip(" |")
        if x: out.append(x)
    return out
EV = [("investor day", ["investor day", "analyst day", "investor and analyst", "analyst and investor", "capital markets day", "investor meeting", "analyst meeting", "investor event", "investor update"]),
      ("conference", ["conference", "fireside", "will present", "to present at", "presenting at", "will participate", "investor presentation", "presentation materials", "slide presentation"]),
      ("guidance", ["guidance", "outlook", "preliminary", "reaffirm", "long-term target", "long-range", "financial targets", "expects full", "expects fiscal", "updated its"])]
SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z])")
def event_sentences(h):
    res = []; seen = set()
    for ln in html_text_lines(h):
        if " | " in ln and len(ln) > 400: continue
        for s in SPLIT.split(ln):
            s = s.strip()
            if not (30 <= len(s) <= 500): continue
            ls = s.lower()
            for kind, kws in EV:
                if any(k in ls for k in kws):
                    if s not in seen: seen.add(s); res.append((kind, s))
                    break
    return res[:14]
PAY = ["medicare", "medicaid", "commercial", "managed care", "private pay", "self-pay", "self pay", "government", "medi-cal", "tricare", "veterans", "health plans", "private insurance", "third-party payor", "third party payor"]
CUS = ["accounted for", "represented approximately", "represented more than", "largest customer", "largest client", "significant customer", "major customer", "10% or more", "more than 10%", "greater than 10%", "top ten customers", "top five customers", "top 10 customers", "top 5 customers", "customer concentration", "concentration of"]
PCT = re.compile(r"\d\s*(%|percent)"); NUMS = re.compile(r"\d+(?:\.\d+)?")
def report_lines(h):
    res = []; seen = set()
    for ln in html_text_lines(h):
        if not (20 <= len(ln) <= 700) or not re.search(r"\d", ln): continue
        ls = ln.lower(); kind = None
        if any(k in ls for k in PAY):
            small = [x for x in NUMS.findall(ln) if 0 < float(x) <= 100]
            if PCT.search(ls) and ("revenue" in ls or "sales" in ls or " | " in ln or "mix" in ls): kind = "payor"
            elif " | " in ln and any(ls.startswith(k) for k in PAY) and len(small) >= 2: kind = "payor"
        if kind is None and any(k in ls for k in CUS) and PCT.search(ls) and ("revenue" in ls or "sales" in ls or "receivable" in ls): kind = "customer"
        if kind and ln not in seen: seen.add(ln); res.append((kind, ln))
    return res[:300]

# ---------------------------------------------------------------- 2: event sentences from 8-Ks
@part("2: investor days, conferences and guidance updates from 8-Ks")
def _():
    lst = pd.read_csv(os.path.join(OUT, "event_8k_list.csv"), dtype=str).fillna("").sort_values("filing_date", ascending=False); n_doc = n_row = 0
    with gzip.open(os.path.join(OUT, "event_sentences.csv.gz"), "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["ticker", "filing_date", "accepted", "accession", "items", "kind", "sentence"])
        for i, x in enumerate(lst.itertuples()):
            if time.time() - T0 > 3.2 * 3600: log("  stopped for time at filing", i, "of", len(lst)); break
            if not x.primary: continue
            rr = get("https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (int(x.cik), x.accession.replace("-", ""), x.primary))
            if rr is None: continue
            n_doc += 1
            for kind, s in event_sentences(rr.text): w.writerow([x.ticker, x.filing_date, x.accepted, x.accession, x.items, kind, s]); n_row += 1
            if i % 1000 == 0: log("  8-Ks done", i, "of", len(lst), "| documents", n_doc, "| sentences", n_row)
    log("  documents read", n_doc, "| sentences kept", n_row)

# ---------------------------------------------------------------- 3: payor mix and customer concentration from annual reports
@part("3: payor mix and customer concentration from annual reports")
def _():
    lst = pd.read_csv(os.path.join(OUT, "annual_report_list.csv"), dtype=str).fillna("").sort_values("filing_date", ascending=False); n_doc = n_row = 0
    with gzip.open(os.path.join(OUT, "annual_report_lines.csv.gz"), "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["ticker", "filing_date", "form", "accession", "kind", "line"])
        for i, x in enumerate(lst.itertuples()):
            if time.time() - T0 > 5.3 * 3600: log("  stopped for time at report", i, "of", len(lst)); break
            if not x.primary: continue
            rr = get("https://www.sec.gov/Archives/edgar/data/%s/%s/%s" % (int(x.cik), x.accession.replace("-", ""), x.primary), timeout=180)
            if rr is None: continue
            n_doc += 1
            for kind, ln in report_lines(rr.text): w.writerow([x.ticker, x.filing_date, x.form, x.accession, kind, ln]); n_row += 1
            if i % 100 == 0: log("  annual reports done", i, "of", len(lst), "| documents", n_doc, "| lines", n_row)
    log("  documents read", n_doc, "| lines kept", n_row)
log("ALL PARTS FINISHED"); LOGF.close()
