#!/usr/bin/env python3
"""
Filing language pull for the healthcare services return drivers study. Version 1.

Source: SEC EDGAR only. Public filings, no keys.
For every 10-K and 10-Q each US name has filed since 2014, the script reads the main document and measures
how much the wording changed from the comparable filing a year earlier:
  - similarity of the whole text, of the risk factors section and of the MD&A section
  - the share of risk factor and MD&A sentences that are new, and the longest new risk factor sentences in full
  - how often a set of words and phrases appears (investigations, liquidity, labor, reimbursement and so on)

The 10-Ks are read first for every name, then the 10-Qs, so a run that hits its time limit still has a
complete annual set.

Outputs (folder "output"):
  filing_text_features.csv    one row per filing: lengths, similarity to a year earlier, share of new sentences, phrase counts
  filing_new_sentences.csv    the longest new risk factor sentences in each filing
  filing_text_status.csv      one row per filing attempted
  run_log.txt
"""
import csv, gzip, html, json, math, os, re, sys, time, datetime, urllib.request, urllib.error
from collections import Counter

OUT = "output"
T0 = time.time()
START = "2014-01-01"
BUDGET = 320 * 60
PAUSE = 0.13
MAX_BYTES = 45 * 1024 * 1024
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


# ----------------------------------------------------------------------------- text handling
STOP = set("the and for that with this from are was were has have had not but its their which will may can our you your they them his her she him who whom been being also such than then there these those into over under upon about above below between during before after other some any all each more most much many when where what while would could should shall does did doing per via including include includes".split())
PHRASES = {
    "investigations": ["subpoena", "civil investigative demand", "qui tam", "whistleblower", "department of justice", "office of inspector general", "false claims act", "investigation", "class action", "securities and exchange commission inquiry"],
    "liquidity": ["going concern", "substantial doubt", "covenant", "waiver", "forbearance", "refinanc", "material weakness", "restatement", "impairment", "default"],
    "labor": ["contract labor", "staffing shortage", "labor shortage", "wage inflation", "turnover", "union", "strike"],
    "reimbursement": ["reimbursement", "rate cut", "sequestration", "redetermination", "risk adjustment", "radv", "star rating", "prior authorization", "denial", "site neutral", "340b", "two-midnight", "provider tax", "work requirement"],
    "demand": ["utilization", "acuity", "volume decline", "membership decline", "attrition", "disenroll", "cancellation", "backlog", "bookings"],
    "new topics": ["tariff", "glp-1", "artificial intelligence", "cybersecurity incident", "ransomware", "inflation", "recession"],
    "tone down": ["adverse", "decline", "decrease", "deteriorat", "unfavorable", "shortfall", "headwind", "pressure", "challenging", "uncertain", "weakness", "loss"],
    "tone up": ["improve", "increase", "growth", "favorable", "strong", "record", "tailwind", "momentum", "exceeded", "expansion"],
}
PHRASE_LIST = [(g, p) for g, ps in PHRASES.items() for p in ps]
SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\(\"\u201c])")
WORD = re.compile(r"[a-z]{3,}")
SECTIONS = {
    "10-K": {"rf": (r"item\s*1a\.?\s*risk\s*factors", [r"item\s*1b\.?\s*unresolved", r"item\s*1c\.?\s*cybersecurity", r"item\s*2\.?\s*properties"]),
             "mda": (r"item\s*7\.?\s*management.{0,3}s\s*discussion", [r"item\s*7a\.?\s*quantitative", r"item\s*8\.?\s*financial\s*statements"])},
    "10-Q": {"rf": (r"item\s*1a\.?\s*risk\s*factors", [r"item\s*2\.?\s*unregistered", r"item\s*3\.?\s*defaults", r"item\s*5\.?\s*other\s*information", r"item\s*6\.?\s*exhibits"]),
             "mda": (r"item\s*2\.?\s*management.{0,3}s\s*discussion", [r"item\s*3\.?\s*quantitative", r"item\s*4\.?\s*controls"])},
}


def to_text(raw):
    t = raw.decode("utf-8", errors="replace")
    t = re.sub(r"(?is)<ix:header.*?</ix:header>", " ", t)
    t = re.sub(r"(?is)<(script|style|head)\b.*?</\1>", " ", t)
    t = re.sub(r"(?i)</(p|div|tr|li|h[1-6]|table|td)>|<br\s*/?>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t)).replace("\xa0", " ")
    return re.sub(r"[ \t\r\f\v]+", " ", t)


def section(text, low, start_pat, end_pats):
    """The longest stretch that starts at the heading and ends at the next heading. This skips the table of contents."""
    best = ""
    for m in re.finditer(start_pat, low):
        ends = []
        for ep in end_pats:
            e = re.search(ep, low[m.end():m.end() + 1500000])
            if e:
                ends.append(m.end() + e.start())
        if ends:
            s = text[m.start():min(ends)]
            if 2000 < len(s) and len(s) > len(best):
                best = s
    return best


def bag(text):
    return Counter(w for w in WORD.findall(text.lower()) if w not in STOP)


def cosine(a, b):
    if not a or not b:
        return ""
    dot = sum(v * b.get(k, 0) for k, v in a.items())
    na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
    return round(dot / (na * nb), 5) if na and nb else ""


def jaccard(a, b):
    if not a or not b:
        return ""
    sa, sb = set(a), set(b)
    return round(len(sa & sb) / len(sa | sb), 5)


def sentences(text):
    out = []
    for s in SENT.split(re.sub(r"\s+", " ", text)):
        key = re.sub(r"[^a-z ]", "", s.lower()); key = re.sub(r"\s+", " ", key).strip()
        if len(key.split()) >= 8:
            out.append((key, s.strip()))
    return out


def measure(raw, form):
    text = to_text(raw); low = text.lower()
    f = {"words": len(WORD.findall(low)), "bag": bag(text)}
    for name, (sp, eps) in SECTIONS[form].items():
        s = section(text, low, sp, eps)
        f["words_" + name] = len(WORD.findall(s.lower())) if s else 0
        f["bag_" + name] = bag(s) if s else None
        f["sent_" + name] = sentences(s) if s else []
    per10k = 10000.0 / max(f["words"], 1)
    f["counts"] = [low.count(p) for g, p in PHRASE_LIST]
    f["groups"] = {g: round(sum(low.count(p) for p in ps) * per10k, 3) for g, ps in PHRASES.items()}
    return f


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
            d = (b.get("filingDate") or [""] * len(forms))[i]
            if form in ("10-K", "10-Q") and d >= START:
                out.append((form, d, (b.get("reportDate") or [""] * len(forms))[i], (b.get("accessionNumber") or [""] * len(forms))[i], (b.get("primaryDocument") or [""] * len(forms))[i]))
    return sorted(set(out), key=lambda r: r[1]), None


def days_apart(a, b):
    try:
        return abs((datetime.date.fromisoformat(a) - datetime.date.fromisoformat(b)).days)
    except ValueError:
        return 9999


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    names = [(l, g) for l, g in UNIVERSE]
    log("Start. %d US names, 10-K and 10-Q filings from %s." % (len(names), START))
    raw, why = sec_get("https://www.sec.gov/files/company_tickers.json")
    if raw is None:
        log("SEC ticker list FAILED: %s" % why); return 0
    cik_of = {str(v.get("ticker", "")).upper(): int(v.get("cik_str")) for v in json.loads(raw.decode("utf-8")).values()}
    fh = ["label", "group", "form", "filing_date", "period", "accession", "words", "words_risk_factors", "words_mda", "compared_with", "compared_filing_date",
          "similarity_all", "similarity_risk_factors", "similarity_mda", "shared_words_all", "new_sentence_share_risk_factors", "new_sentence_share_mda",
          "dropped_sentence_share_risk_factors", "words_change"] + ["per10k_" + g.replace(" ", "_") for g in PHRASES] + ["n_" + p.replace(" ", "_").replace("-", "_") for g, p in PHRASE_LIST]
    write_rows("filing_text_features.csv", fh, [])
    write_rows("filing_new_sentences.csv", ["label", "form", "filing_date", "accession", "rank", "sentence"], [])
    sh = ["label", "form", "filing_date", "accession", "result", "bytes"]
    lists, status = {}, []
    for n, (label, grp) in enumerate(names):
        cik = cik_of.get(us_symbol(label))
        if cik is None:
            status.append((label, "", "", "", "NOT FOUND in the SEC ticker list", 0)); continue
        fl, why = filings_for(cik)
        if fl is None:
            status.append((label, "", "", "", "FILING LIST FAILED: %s" % why, 0)); continue
        lists[label] = (cik, grp, fl)
        if (n + 1) % 50 == 0:
            log("Filing lists: %d of %d names, %d filings so far" % (n + 1, len(names), sum(len(v[2]) for v in lists.values())))
    total = sum(len(v[2]) for v in lists.values())
    log("Filings to read: %d (%d 10-K, %d 10-Q)" % (total, sum(1 for v in lists.values() for f in v[2] if f[0] == "10-K"), sum(1 for v in lists.values() for f in v[2] if f[0] == "10-Q")))
    done, started = 0, time.time()
    for form in ("10-K", "10-Q"):                                     # the annual filings first, so a run that times out still has a complete annual set
        for label, (cik, grp, fl) in lists.items():
            hist, feats, news = [], [], []
            for (fm, fdate, period, acc, doc) in [f for f in fl if f[0] == form]:
                if time.time() - started > BUDGET:
                    status.append((label, fm, fdate, acc, "SKIPPED, time budget", 0)); continue
                if not doc:
                    status.append((label, fm, fdate, acc, "NO MAIN DOCUMENT LISTED", 0)); continue
                raw, why = sec_get("https://www.sec.gov/Archives/edgar/data/%d/%s/%s" % (cik, acc.replace("-", ""), doc))
                if raw is None:
                    status.append((label, fm, fdate, acc, "NOT READ: %s" % why, 0)); continue
                try:
                    f = measure(raw, fm)
                except Exception as e:
                    status.append((label, fm, fdate, acc, "FAILED: %s" % str(e)[:100], len(raw))); continue
                # the comparable filing: the last 10-K, or the 10-Q for the same quarter a year earlier
                prev = None
                for h in reversed(hist):
                    gap = days_apart(period or fdate, h["period"] or h["fdate"])
                    if 300 <= gap <= 430:
                        prev = h; break
                row = [label, grp, fm, fdate, period, acc, f["words"], f["words_rf"], f["words_mda"]]
                if prev is not None:
                    cur_rf = {k for k, s in f["sent_rf"]}; old_rf = {k for k, s in prev["sent_rf"]}
                    cur_md = {k for k, s in f["sent_mda"]}; old_md = {k for k, s in prev["sent_mda"]}
                    new_rf = round(len(cur_rf - old_rf) / len(cur_rf), 4) if cur_rf and old_rf else ""
                    new_md = round(len(cur_md - old_md) / len(cur_md), 4) if cur_md and old_md else ""
                    drop_rf = round(len(old_rf - cur_rf) / len(old_rf), 4) if cur_rf and old_rf else ""
                    row += [prev["acc"], prev["fdate"], cosine(f["bag"], prev["bag"]), cosine(f["bag_rf"], prev["bag_rf"]) if f["bag_rf"] and prev["bag_rf"] else "",
                            cosine(f["bag_mda"], prev["bag_mda"]) if f["bag_mda"] and prev["bag_mda"] else "", jaccard(f["bag"], prev["bag"]), new_rf, new_md, drop_rf,
                            round(f["words"] / prev["words"] - 1, 4) if prev["words"] else ""]
                    if old_rf:
                        fresh = sorted([s for k, s in f["sent_rf"] if k not in old_rf], key=len, reverse=True)[:6]
                        news += [(label, fm, fdate, acc, i + 1, s[:600]) for i, s in enumerate(fresh)]
                else:
                    row += ["", "", "", "", "", "", "", "", "", ""]
                row += [f["groups"][g] for g in PHRASES] + f["counts"]
                feats.append(row)
                hist.append({"acc": acc, "fdate": fdate, "period": period, "words": f["words"], "bag": f["bag"], "bag_rf": f["bag_rf"], "bag_mda": f["bag_mda"], "sent_rf": f["sent_rf"], "sent_mda": f["sent_mda"]})
                hist = hist[-6:]
                status.append((label, fm, fdate, acc, "ok", len(raw))); done += 1
            write_rows("filing_text_features.csv", None, feats, mode="a")
            write_rows("filing_new_sentences.csv", None, news, mode="a")
        write_rows("filing_text_status.csv", sh, status)
        log("%s filings finished: %d filings read so far, %d minutes in" % (form, done, int((time.time() - started) / 60)))
    write_rows("filing_text_status.csv", sh, status)
    log("Total: %d of %d filings read." % (done, total))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
