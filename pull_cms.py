#!/usr/bin/env python3
"""
CMS pull for the healthcare services return drivers study. Version 2.

Source: CMS only. Public files, no keys.
  1. Medicare Advantage and Part D enrollment by parent company, by month, from December 2014.
     Version 1 only reached back to August 2023 because older months sit under different web addresses
     on the CMS listing page. This version reads every address form on that page.
  2. Weekly occupied beds by nursing home chain, from the weekly file nursing homes report through the
     CDC's safety network and CMS republishes. This is the timely series. CMS posts it within about two weeks.
  3. Daily census from the quarterly staffing files, only for the six quarters that failed in version 1
     with a "too many requests" error, plus any quarter posted since. The script now waits and retries.

Outputs (folder "output"):
  ma_enrollment_by_parent.csv           month, parent organization, organization type, plan type, enrollment, contracts
  ma_enrollment_status.csv              one row per monthly report
  nursing_home_chains.csv               chain, facilities and certified beds as CMS lists them today
  nursing_home_beds_weekly.csv          chain, week ending, occupied beds, all beds, facilities reporting
  nursing_home_beds_weekly_state.csv    the same by state
  nursing_home_beds_status.csv          one row per weekly-file download
  nursing_home_census_weekly.csv        chain, week, resident-days, facility-days (missing quarters only)
  nursing_home_census_state.csv         the same by state
  nursing_home_status.csv               one row per quarterly staffing file
  run_log.txt

Part 2 is new and untested against the live CMS catalog. The log records what the catalog listed and the
column names of the first file, so it can be fixed from the log if it finds nothing.
"""
import csv, io, json, os, re, sys, time, zipfile, datetime, tempfile, urllib.request, urllib.error

OUT = "output"
T0 = time.time()
MA_FROM = (2014, 12)
NH_BUDGET = 40 * 60
BEDS_BUDGET = 40 * 60
# quarters that failed in version 1. Anything that starts after NEWER_THAN is also read.
PBJ_MISSING = {"2017-01-01", "2018-07-01", "2018-10-01", "2019-01-01", "2019-04-01", "2020-10-01"}
NEWER_THAN = "2026-04-01"
UAS = [{"User-Agent": "external-factors-research-pull/1.0"}, {}, {"User-Agent": "curl/8.5.0"}]
CMS = "https://www.cms.gov"
MA_LIST = CMS + "/data-research/statistics-trends-and-reports/medicare-advantagepart-d-contract-and-enrollment-data/monthly-enrollment-contract"
MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}


def log(msg):
    stamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    line = "%s UTC  %s" % (stamp, msg)
    print(line, flush=True)
    try:
        with open(os.path.join(OUT, "run_log.txt"), "a") as f:
            f.write(line + "\n")
    except OSError:
        pass


def write_rows(name, header, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(header); w.writerows(rows)


def get(url, timeout=90):
    """Returns (bytes, None) or (None, reason). Waits and retries when the site says too many requests."""
    last = None
    for wait in (0, 120, 300):
        if wait:
            log("   too many requests, waiting %d seconds before trying again" % wait); time.sleep(wait)
        busy = False
        for h in UAS:
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                    return r.read(), None
            except urllib.error.HTTPError as e:
                last = "HTTP %s" % e.code
                if e.code == 404:
                    return None, last
                if e.code == 429:
                    busy = True; break
                time.sleep(2)
            except Exception as e:
                last = str(e)[:100]; time.sleep(2)
        if not busy:
            break
    return None, last


def download_to_file(url, timeout=900, suffix=".csv"):
    """Streams a large file to disk. Returns (path, None) or (None, reason). Waits and retries on too many requests."""
    last = None
    for wait in (0, 120, 300, 600):
        if wait:
            log("   too many requests, waiting %d seconds before trying again" % wait); time.sleep(wait)
        busy = False
        for h in UAS:
            tmp = None
            try:
                tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
                with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                    while True:
                        chunk = r.read(4 * 1024 * 1024)
                        if not chunk:
                            break
                        tmp.write(chunk)
                tmp.close()
                return tmp.name, None
            except Exception as e:
                last = str(e)[:100]
                try:
                    tmp.close(); os.remove(tmp.name)
                except Exception:
                    pass
                if "429" in last:
                    busy = True; break
                time.sleep(3)
        if not busy:
            break
    return None, last


def month_of(text):
    t = text.lower()
    m = re.search(r"(20\d\d)[-_ ]?(0[1-9]|1[0-2])(?!\d)", t)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = re.search(r"(" + "|".join(MONTHS) + r")[-_ ]?(20\d\d)", t)
    if m:
        return int(m.group(2)), MONTHS[m.group(1)]
    m = re.search(r"(20\d\d)[-_ ]?(" + "|".join(MONTHS) + r")", t)
    if m:
        return int(m.group(1)), MONTHS[m.group(2)]
    return None


# ----------------------------------------------------------------------------- 1. MA enrollment by parent
def find(header, *words):
    for i, h in enumerate(header):
        if all(w in h for w in words):
            return i
    return None


def read_contract_csv(z):
    """Finds the contract-level table in the zip and returns rows of (parent, org type, plan type, enrollment)."""
    tables = []
    for n in z.namelist():
        if not n.lower().endswith(".csv"):
            continue
        text = z.read(n).decode("latin-1")
        rdr = csv.reader(io.StringIO(text))
        try:
            header = [h.strip().lower() for h in next(rdr)]
        except StopIteration:
            continue
        tables.append((n, header, list(rdr)))
    parent_of, info = {}, {}
    for n, header, rows in tables:                              # a table that names the parent for each contract
        ci, pi = find(header, "contract", "n") if find(header, "contract", "n") is not None else find(header, "contract"), find(header, "parent")
        if ci is not None and pi is not None:
            oi, ti = find(header, "organization type"), find(header, "plan type")
            for r in rows:
                if len(r) > max(ci, pi) and r[ci].strip():
                    parent_of[r[ci].strip()] = r[pi].strip()
                    info[r[ci].strip()] = (r[oi].strip() if oi is not None and len(r) > oi else "", r[ti].strip() if ti is not None and len(r) > ti else "")
    out, used = [], None
    for n, header, rows in tables:                              # the table with enrollment by contract
        ci = find(header, "contract", "n") if find(header, "contract", "n") is not None else find(header, "contract")
        ei = header.index("enrollment") if "enrollment" in header else (find(header, "total", "enroll") if find(header, "total", "enroll") is not None else find(header, "enroll"))
        if ci is None or ei is None:
            continue
        pi, oi, ti, mi = find(header, "parent"), find(header, "organization type"), find(header, "plan type"), find(header, "marketing")
        for r in rows:
            if len(r) <= max(ci, ei):
                continue
            c = r[ci].strip()
            try:
                e = float(r[ei].replace(",", "").strip())
            except ValueError:
                continue                                         # CMS shows an asterisk where enrollment is 10 or fewer
            parent = (r[pi].strip() if pi is not None and len(r) > pi else "") or parent_of.get(c, "") or (r[mi].strip() if mi is not None and len(r) > mi else "")
            ot = (r[oi].strip() if oi is not None and len(r) > oi else "") or info.get(c, ("", ""))[0]
            pt = (r[ti].strip() if ti is not None and len(r) > ti else "") or info.get(c, ("", ""))[1]
            out.append((parent or "Not stated", ot, pt, e, c))
        used = (n, header)
        break
    return out, used


def pull_ma():
    raw, why = get(MA_LIST)
    if raw is None:
        log("MA enrollment: listing page not read (%s)" % why); return
    html_ = raw.decode("utf-8", errors="replace")
    # every monthly report on the page, whatever folder its address sits in
    found = re.findall(r'href="([^"]*?enrollment-(?:by-)?contract-(20\d\d)-(\d\d)[^"/]*)"', html_)
    cands = {}
    for href, y, mo in found:
        ym = (int(y), int(mo))
        if ym < MA_FROM or not 1 <= ym[1] <= 12:
            continue
        url = href if href.startswith("http") else CMS + href
        if url not in cands.setdefault(ym, []):
            cands[ym].append(url)
    log("MA enrollment: listing page read, %d monthly reports from %d-%02d on" % (len(cands), MA_FROM[0], MA_FROM[1]))
    rows, status, last_header = [], [], None
    for ym in sorted(cands, reverse=True):
        mon = "%d-%02d" % ym; done = False; note = ""
        for page in cands[ym]:
            raw, why = get(page)
            if raw is None:
                note = "PAGE NOT READ: %s" % why; continue
            zips = re.findall(r'href="([^"]+\.zip)"', raw.decode("utf-8", errors="replace"))
            if not zips:
                note = "NO ZIP LINK ON PAGE"; continue
            zurl = zips[0] if zips[0].startswith("http") else CMS + zips[0]
            zraw, why = get(zurl, timeout=180)
            if zraw is None:
                note = "ZIP NOT READ: %s" % why; continue
            try:
                z = zipfile.ZipFile(io.BytesIO(zraw))
                recs, used = read_contract_csv(z)
                if not recs:
                    note = "NO ENROLLMENT TABLE FOUND. Files: %s" % ", ".join(z.namelist())[:160]; continue
                agg = {}
                for parent, ot, pt, e, c in recs:
                    a = agg.setdefault((parent, ot, pt), [0.0, set()]); a[0] += e; a[1].add(c)
                rows += [(mon, k[0], k[1], k[2], v[0], len(v[1])) for k, v in sorted(agg.items())]
                status.append((page, zurl, "ok", mon, len(recs))); done = True
                if used[1] != last_header:
                    last_header = used[1]
                    log("MA enrollment: columns in the %s file: %s" % (mon, ", ".join(used[1])[:260]))
                break
            except Exception as e:
                note = "FAILED: %s" % str(e)[:120]
        if not done:
            status.append((cands[ym][0], "", note or "NOT READ", mon, 0))
        if len(status) % 24 == 0:
            log("MA enrollment: %d monthly reports read, back to %s" % (sum(1 for x in status if x[2] == "ok"), mon))
            write_rows("ma_enrollment_by_parent.csv", ["month", "parent_organization", "organization_type", "plan_type", "enrollment", "contracts"], rows)
            write_rows("ma_enrollment_status.csv", ["report_page", "zip", "result", "month", "contracts_read"], status)
        time.sleep(0.4)
    write_rows("ma_enrollment_by_parent.csv", ["month", "parent_organization", "organization_type", "plan_type", "enrollment", "contracts"], rows)
    write_rows("ma_enrollment_status.csv", ["report_page", "zip", "result", "month", "contracts_read"], status)
    log("MA enrollment total: %d monthly reports listed, %d read, %d rows" % (len(cands), sum(1 for x in status if x[2] == "ok"), len(rows)))


# ----------------------------------------------------------------------------- nursing home chain list
def provider_info_url():
    raw, why = get("https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/4pq5-n9py")
    if raw is not None:
        try:
            for dist in json.loads(raw.decode("utf-8")).get("distribution") or []:
                d = dist.get("data", dist)
                if d.get("downloadURL"):
                    return d["downloadURL"]
        except Exception:
            pass
    raw, why = get("https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items", timeout=180)
    if raw is not None:
        try:
            for ds in json.loads(raw.decode("utf-8")):
                if str(ds.get("title", "")).strip().lower() == "provider information" and "nursing" in json.dumps(ds.get("theme", "")).lower():
                    for dist in ds.get("distribution") or []:
                        d = dist.get("data", dist)
                        if d.get("downloadURL"):
                            return d["downloadURL"]
        except Exception:
            pass
    return None


def chain_map():
    url = provider_info_url()
    if not url:
        log("Nursing homes: could not find the provider information file, so facilities will not be grouped by chain."); return {}, {}
    raw, why = get(url, timeout=300)
    if raw is None:
        log("Nursing homes: provider information file not read (%s)" % why); return {}, {}
    rdr = csv.reader(io.StringIO(raw.decode("utf-8", errors="replace")))
    header = [h.strip().lower() for h in next(rdr)]
    ci = find(header, "certification number") if find(header, "certification number") is not None else find(header, "ccn")
    ni = find(header, "chain name") if find(header, "chain name") is not None else find(header, "affiliated entity name")
    bi, si = find(header, "certified beds"), find(header, "state")
    log("Nursing homes: provider information read from %s. Chain column found: %s" % (url.rsplit("/", 1)[-1][:60], "yes" if ni is not None else "no"))
    ccn_chain, chains = {}, {}
    for r in rdr:
        if ci is None or len(r) <= ci:
            continue
        ch = (r[ni].strip() if ni is not None and len(r) > ni else "") or "No chain listed"
        ccn_chain[r[ci].strip().zfill(6)] = ch
        c = chains.setdefault(ch, [0, 0.0]); c[0] += 1
        try:
            c[1] += float(r[bi]) if bi is not None and len(r) > bi and r[bi] else 0.0
        except ValueError:
            pass
    write_rows("nursing_home_chains.csv", ["chain", "facilities_today", "certified_beds_today"], [(k, v[0], v[1]) for k, v in sorted(chains.items(), key=lambda x: -x[1][0])])
    return ccn_chain, chains


_CATALOG = None


def catalog():
    """The CMS data catalog, read once."""
    global _CATALOG
    if _CATALOG is None:
        raw, why = get("https://data.cms.gov/data.json", timeout=300)
        if raw is None:
            log("Nursing homes: the CMS data catalog was not read (%s)" % why); _CATALOG = []
        else:
            try:
                _CATALOG = json.loads(raw.decode("utf-8")).get("dataset") or []
            except Exception as e:
                log("Nursing homes: the CMS data catalog could not be parsed (%s)" % str(e)[:100]); _CATALOG = []
    return _CATALOG


def dates_in(x):
    return re.findall(r"(20\d\d-\d\d-\d\d)", str(x))


def iso_day(v):
    v = (v or "").strip()
    m = re.match(r"(\d{4})-(\d{2})-(\d{2})", v)
    if m:
        return v[:10]
    m = re.match(r"(\d{1,2})/(\d{1,2})/(\d{2,4})", v)
    if m:
        y = int(m.group(3)); y = y + 2000 if y < 100 else y
        return "%04d-%02d-%02d" % (y, int(m.group(1)), int(m.group(2)))
    return ""


def csv_streams(path):
    """Yields (name, text stream) for a csv file, or for each csv inside a zip."""
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        for n in z.namelist():
            if n.lower().endswith(".csv"):
                yield n, io.TextIOWrapper(z.open(n), encoding="latin-1", newline="")
    else:
        with open(path, newline="", encoding="latin-1") as f:
            yield os.path.basename(path), f


# ----------------------------------------------------------------------------- 2. weekly occupied beds
def pull_weekly_beds(ccn_chain, chains):
    cands = []
    for ds in catalog():
        t = str(ds.get("title", "")).lower()
        if "nursing home" in t and "covid" in t:
            for dist in ds.get("distribution") or []:
                u = dist.get("downloadURL") or ""
                if u.lower().split("?")[0].endswith((".csv", ".zip")):
                    d = (dates_in(dist.get("title")) or dates_in(dist.get("temporal"))[-1:] or dates_in(dist.get("modified")) or dates_in(u) or [""])[0]
                    cands.append((d, str(ds.get("title", ""))[:60], str(dist.get("title") or "")[:70], u))
    seen, uniq = set(), []
    main_title = lambda c: c[1].strip().lower() == "covid-19 nursing home data"
    for c in sorted([c for c in cands if main_title(c)], reverse=True) + sorted([c for c in cands if not main_title(c)], reverse=True):   # the main dataset first, newest first
        if c[3] not in seen:
            seen.add(c[3]); uniq.append(c)
    log("Weekly beds: %d downloadable files listed under %d dataset titles. Newest five: %s" % (len(uniq), len({c[1] for c in uniq}), " | ".join("%s %s" % (c[0], c[3].rsplit("/", 1)[-1][:50]) for c in uniq[:5])))
    started = time.time(); by_chain, by_state, status = {}, {}, []
    covered, tried, fails, header_logged = set(), 0, 0, False
    while uniq and tried < 9 and fails < 3 and time.time() - started < BEDS_BUDGET:
        if not covered:
            pick = uniq[0]
        else:
            older = [c for c in uniq if c[0] and c[0] < min(covered)]       # a version dated before the earliest week already in hand
            if not older:
                break
            pick = older[0]
        uniq = [c for c in uniq if c is not pick]; tried += 1
        path, why = download_to_file(pick[3], suffix=".zip" if pick[3].lower().split("?")[0].endswith(".zip") else ".csv")
        if path is None:
            status.append((pick[0], pick[3], "NOT READ: %s" % why, 0, "", "")); fails += 1; continue
        n, weeks = 0, set()
        try:
            for name, f in csv_streams(path):
                rdr = csv.reader(f)
                header = [h.strip().lower() for h in next(rdr)]
                wi = find(header, "week ending")
                pi = find(header, "federal provider number") if find(header, "federal provider number") is not None else (find(header, "provider number") if find(header, "provider number") is not None else find(header, "ccn"))
                oi = find(header, "total number of occupied beds") if find(header, "total number of occupied beds") is not None else find(header, "occupied beds")
                bi, qi, si = find(header, "number of all beds"), find(header, "passed quality assurance"), find(header, "provider state")
                if not header_logged:
                    log("Weekly beds: first file %s has %d columns. Week, provider, occupied beds and all beds columns found: %s. First columns: %s" % (name[:50], len(header), [x is not None for x in (wi, pi, oi, bi)], ", ".join(header[:14])[:300]))
                    header_logged = True
                if None in (wi, pi, oi, bi):
                    continue
                need = max(wi, pi, oi, bi)
                for r in rdr:
                    if len(r) <= need:
                        continue
                    wk = iso_day(r[wi])
                    if not wk or wk in covered:
                        continue
                    if qi is not None and len(r) > qi and r[qi].strip().upper().startswith("N"):
                        continue
                    try:
                        occ = float(r[oi]); beds = float(r[bi])
                    except ValueError:
                        continue
                    if beds <= 0 or occ < 0 or occ > 1.5 * beds:
                        continue
                    ch = ccn_chain.get(r[pi].strip().zfill(6), "No chain listed")
                    a = by_chain.setdefault((ch, wk), [0.0, 0.0, 0]); a[0] += occ; a[1] += beds; a[2] += 1
                    if si is not None and len(r) > si:
                        b = by_state.setdefault((r[si].strip(), wk), [0.0, 0.0, 0]); b[0] += occ; b[1] += beds; b[2] += 1
                    weeks.add(wk); n += 1
            if n:
                covered |= weeks
                status.append((pick[0], pick[3], "ok", n, min(weeks), max(weeks)))
                log("Weekly beds: %s read, %d facility-weeks, weeks ending %s to %s" % (pick[3].rsplit("/", 1)[-1][:50], n, min(weeks), max(weeks)))
            else:
                status.append((pick[0], pick[3], "NO USABLE ROWS", 0, "", "")); fails += 1
        except Exception as e:
            status.append((pick[0], pick[3], "FAILED: %s" % str(e)[:120], n, "", "")); fails += 1
            log("Weekly beds: %s FAILED: %s" % (pick[3].rsplit("/", 1)[-1][:50], str(e)[:120]))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        write_rows("nursing_home_beds_status.csv", ["version_date", "file", "result", "facility_weeks", "first_week", "last_week"], status)
        if covered and min(covered) <= "2020-06-30":
            break
        time.sleep(15)
    keep = {c for c, v in chains.items() if v[0] >= 5} | {"No chain listed"}
    rolled = {}
    for (ch, wk), v in by_chain.items():
        k = (ch if ch in keep else "Chains with fewer than five facilities", wk)
        a = rolled.setdefault(k, [0.0, 0.0, 0]); a[0] += v[0]; a[1] += v[1]; a[2] += v[2]
    write_rows("nursing_home_beds_weekly.csv", ["chain", "week_ending", "occupied_beds", "all_beds", "facilities_reporting"], [(k[0], k[1], round(v[0], 1), round(v[1], 1), v[2]) for k, v in sorted(rolled.items())])
    write_rows("nursing_home_beds_weekly_state.csv", ["state", "week_ending", "occupied_beds", "all_beds", "facilities_reporting"], [(k[0], k[1], round(v[0], 1), round(v[1], 1), v[2]) for k, v in sorted(by_state.items())])
    write_rows("nursing_home_beds_status.csv", ["version_date", "file", "result", "facility_weeks", "first_week", "last_week"], status)
    log("Weekly beds total: %d files read, %d chain and week rows, weeks ending %s to %s" % (sum(1 for x in status if x[2] == "ok"), len(rolled), min(covered) if covered else "none", max(covered) if covered else "none"))


# ----------------------------------------------------------------------------- 3. quarterly staffing files, missing quarters only
def staffing_files():
    out = []
    for ds in catalog():
        t = str(ds.get("title", "")).lower()
        if "daily nurse staffing" in t and "non-nurse" not in t and "non nurse" not in t:
            for dist in ds.get("distribution") or []:
                u = dist.get("downloadURL") or ""
                if u.lower().endswith(".csv"):
                    d = dates_in(dist.get("temporal")) or dates_in(dist.get("title"))
                    out.append((d[0] if d else "", u))
    seen, uniq = set(), []
    for t, u in sorted(out, reverse=True):
        if u not in seen:
            seen.add(u); uniq.append((t, u))
    return uniq


def pull_nursing_homes(ccn_chain, chains):
    files = staffing_files()
    todo = [(t, u) for t, u in files if t in PBJ_MISSING or t > NEWER_THAN]
    log("Staffing files: %d listed in the CMS catalog, %d to read (the quarters missing from version 1 and anything newer): %s" % (len(files), len(todo), ", ".join(t for t, u in todo)))
    started = time.time(); by_chain, by_state, status = {}, {}, []
    for label, url in todo:
        if time.time() - started > NH_BUDGET:
            status.append((label, url, "SKIPPED, time budget", 0)); continue
        path, why = download_to_file(url)
        if path is None:
            status.append((label, url, "NOT READ: %s" % why, 0)); continue
        n = 0
        try:
            with open(path, newline="", encoding="latin-1") as f:
                rdr = csv.reader(f)
                header = [h.strip().lower() for h in next(rdr)]
                pi, di, mi, si = header.index("provnum"), header.index("workdate"), header.index("mdscensus"), (header.index("state") if "state" in header else None)
                for r in rdr:
                    try:
                        d = r[di]; cen = float(r[mi])
                        day = datetime.date(int(d[:4]), int(d[4:6]), int(d[6:8]))
                    except (ValueError, IndexError):
                        continue
                    wk = (day - datetime.timedelta(days=day.weekday())).isoformat()
                    ch = ccn_chain.get(r[pi].strip().zfill(6), "No chain listed")
                    a = by_chain.setdefault((ch, wk), [0.0, 0]); a[0] += cen; a[1] += 1
                    if si is not None:
                        b = by_state.setdefault((r[si].strip(), wk), [0.0, 0]); b[0] += cen; b[1] += 1
                    n += 1
            status.append((label, url, "ok", n))
            log("Staffing files: quarter starting %s read, %d facility-days" % (label, n))
        except Exception as e:
            status.append((label, url, "FAILED: %s" % str(e)[:120], n))
            log("Staffing files: quarter starting %s FAILED: %s" % (label, str(e)[:120]))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        write_rows("nursing_home_status.csv", ["quarter_start", "file", "result", "facility_days"], status)
        time.sleep(20)
    keep = {c for c, v in chains.items() if v[0] >= 5} | {"No chain listed"}
    rolled = {}
    for (ch, wk), v in by_chain.items():
        k = (ch if ch in keep else "Chains with fewer than five facilities", wk)
        a = rolled.setdefault(k, [0.0, 0]); a[0] += v[0]; a[1] += v[1]
    write_rows("nursing_home_census_weekly.csv", ["chain", "week_starting", "resident_days", "facility_days"], [(k[0], k[1], round(v[0], 1), v[1]) for k, v in sorted(rolled.items())])
    write_rows("nursing_home_census_state.csv", ["state", "week_starting", "resident_days", "facility_days"], [(k[0], k[1], round(v[0], 1), v[1]) for k, v in sorted(by_state.items())])
    write_rows("nursing_home_status.csv", ["quarter_start", "file", "result", "facility_days"], status)
    log("Staffing files total: %d read, %d chain and week rows" % (sum(1 for x in status if x[2] == "ok"), len(rolled)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start.")
    try:
        pull_ma()
    except Exception as e:
        log("MA enrollment block FAILED: %s" % str(e)[:160])
    ccn_chain, chains = {}, {}
    try:
        ccn_chain, chains = chain_map()
    except Exception as e:
        log("Chain list FAILED: %s" % str(e)[:160])
    for name, fn in (("Weekly beds", pull_weekly_beds), ("Staffing files", pull_nursing_homes)):
        try:
            fn(ccn_chain, chains)
        except Exception as e:
            log("%s block FAILED: %s" % (name, str(e)[:160]))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
