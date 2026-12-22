#!/usr/bin/env python3
"""
CMS pull for the healthcare services return drivers study. Version 1.

Source: CMS only. Public files, no keys.
  1. Medicare Advantage and Part D enrollment by parent company, by month.
     From the CMS "Monthly Enrollment by Contract" reports. The script walks the CMS listing of monthly
     reports, downloads each month's file and adds up enrollment by parent organization and plan type.
  2. Nursing home census by operator, by week.
     From the CMS Payroll Based Journal daily staffing files, which carry each facility's resident census
     for every day. Facilities are grouped by the chain CMS lists for them today, so the history shows
     today's portfolio followed back in time.

Outputs (folder "output"):
  ma_enrollment_by_parent.csv     month, parent organization, organization type, plan type, enrollment, contracts
  ma_enrollment_status.csv        one row per monthly report
  nursing_home_chains.csv         chain, facilities and certified beds as CMS lists them today
  nursing_home_census_weekly.csv  chain, week, resident-days, facility-days
  nursing_home_census_state.csv   state, week, resident-days, facility-days
  nursing_home_status.csv         one row per quarterly staffing file
  run_log.txt

The first run is also a test of where CMS keeps these files. If a block finds nothing, the log says what it saw.
"""
import csv, io, json, os, re, sys, time, zipfile, datetime, tempfile, urllib.request, urllib.error

OUT = "output"
T0 = time.time()
MA_FROM = 2015
NH_BUDGET = 70 * 60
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
    """Returns (bytes, None) or (None, reason)."""
    last = None
    for h in UAS:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=timeout) as r:
                return r.read(), None
        except urllib.error.HTTPError as e:
            last = "HTTP %s" % e.code
            if e.code == 404:
                return None, last
            time.sleep(2)
        except Exception as e:
            last = str(e)[:100]; time.sleep(2)
    return None, last


def download_to_file(url, timeout=900):
    """Streams a large file to disk. Returns (path, None) or (None, reason)."""
    last = None
    for h in UAS:
        try:
            tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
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
            time.sleep(3)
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
        ei = find(header, "enroll")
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
    pages, seen = [], set()
    for p in range(0, 40):
        raw, why = get(MA_LIST + ("?page=%d" % p if p else ""))
        if raw is None:
            log("MA enrollment: listing page %d not read (%s)" % (p, why)); break
        html_ = raw.decode("utf-8", errors="replace")
        links = re.findall(r'href="(/data-research/statistics-trends-and-reports/medicare-advantagepart-d-contract-and-enrollment-data/monthly-enrollment-contract/[^"#?]+)"', html_)
        new = [l for l in links if l not in seen]
        if p == 0:
            log("MA enrollment: listing page read, %d report links on the first page. Examples: %s" % (len(new), "; ".join(l.rsplit("/", 1)[-1] for l in new[:3])))
        if not new:
            break
        for l in new:
            seen.add(l); pages.append(l)
        time.sleep(0.3)
    rows, status = [], []
    for l in pages:
        ym = month_of(l.rsplit("/", 1)[-1])
        if ym and ym[0] < MA_FROM:
            continue
        raw, why = get(CMS + l)
        if raw is None:
            status.append((l, "", "PAGE NOT READ: %s" % why, 0, 0)); continue
        zips = re.findall(r'href="([^"]+\.zip)"', raw.decode("utf-8", errors="replace"))
        if not zips:
            status.append((l, "", "NO ZIP LINK ON PAGE", 0, 0)); continue
        zurl = zips[0] if zips[0].startswith("http") else CMS + zips[0]
        ym = ym or month_of(zurl.rsplit("/", 1)[-1])
        zraw, why = get(zurl, timeout=180)
        if zraw is None:
            status.append((l, zurl, "ZIP NOT READ: %s" % why, 0, 0)); continue
        try:
            z = zipfile.ZipFile(io.BytesIO(zraw))
            recs, used = read_contract_csv(z)
            ym = ym or month_of(" ".join(z.namelist()))
            if not recs or not ym:
                status.append((l, zurl, "NO ENROLLMENT TABLE FOUND. Files: %s" % ", ".join(z.namelist())[:160], 0, 0)); continue
            agg = {}
            for parent, ot, pt, e, c in recs:
                a = agg.setdefault((parent, ot, pt), [0.0, set()]); a[0] += e; a[1].add(c)
            mon = "%d-%02d" % ym
            rows += [(mon, k[0], k[1], k[2], v[0], len(v[1])) for k, v in sorted(agg.items())]
            status.append((l, zurl, "ok", mon, len(recs)))
            if len(status) % 12 == 0:
                log("MA enrollment: %d monthly reports read, latest handled %s" % (sum(1 for s in status if s[2] == "ok"), mon))
            if len([s for s in status if s[2] == "ok"]) == 1:
                log("MA enrollment: first table read was %s with columns: %s" % (used[0], ", ".join(used[1])[:300]))
        except Exception as e:
            status.append((l, zurl, "FAILED: %s" % str(e)[:120], 0, 0))
        write_rows("ma_enrollment_by_parent.csv", ["month", "parent_organization", "organization_type", "plan_type", "enrollment", "contracts"], rows)
        write_rows("ma_enrollment_status.csv", ["report_page", "zip", "result", "month", "contracts_read"], status)
        time.sleep(0.3)
    write_rows("ma_enrollment_by_parent.csv", ["month", "parent_organization", "organization_type", "plan_type", "enrollment", "contracts"], rows)
    write_rows("ma_enrollment_status.csv", ["report_page", "zip", "result", "month", "contracts_read"], status)
    log("MA enrollment total: %d report pages found, %d read, %d rows" % (len(pages), sum(1 for s in status if s[2] == "ok"), len(rows)))


# ----------------------------------------------------------------------------- 2. nursing home census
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


def staffing_files():
    raw, why = get("https://data.cms.gov/data.json", timeout=300)
    if raw is None:
        log("Nursing homes: the CMS data catalog was not read (%s)" % why); return []
    out = []
    try:
        for ds in json.loads(raw.decode("utf-8")).get("dataset") or []:
            t = str(ds.get("title", "")).lower()
            if "daily nurse staffing" in t and "non-nurse" not in t and "non nurse" not in t:
                for dist in ds.get("distribution") or []:
                    u = dist.get("downloadURL") or ""
                    if u.lower().endswith(".csv"):
                        out.append((str(dist.get("temporal") or dist.get("title") or ""), u))
    except Exception as e:
        log("Nursing homes: the CMS data catalog could not be parsed (%s)" % str(e)[:100])
    seen, uniq = set(), []
    for t, u in sorted(out, reverse=True):
        if u not in seen:
            seen.add(u); uniq.append((t, u))
    return uniq


def pull_nursing_homes():
    ccn_chain, chains = chain_map()
    files = staffing_files()
    log("Nursing homes: %d quarterly staffing files listed in the CMS catalog%s" % (len(files), (". Newest: " + files[0][0][:40]) if files else ""))
    started = time.time(); by_chain, by_state, status = {}, {}, []
    for label, url in files:                                     # newest first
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
            log("Nursing homes: %s read, %d facility-days" % (label[:40], n))
        except Exception as e:
            status.append((label, url, "FAILED: %s" % str(e)[:120], n))
            log("Nursing homes: %s FAILED: %s" % (label[:40], str(e)[:120]))
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        write_rows("nursing_home_status.csv", ["period", "file", "result", "facility_days"], status)
    keep = {c for c, v in chains.items() if v[0] >= 5} | {"No chain listed"}
    rolled = {}
    for (ch, wk), v in by_chain.items():
        k = (ch if ch in keep else "Chains with fewer than five facilities", wk)
        a = rolled.setdefault(k, [0.0, 0]); a[0] += v[0]; a[1] += v[1]
    write_rows("nursing_home_census_weekly.csv", ["chain", "week_starting", "resident_days", "facility_days"], [(k[0], k[1], round(v[0], 1), v[1]) for k, v in sorted(rolled.items())])
    write_rows("nursing_home_census_state.csv", ["state", "week_starting", "resident_days", "facility_days"], [(k[0], k[1], round(v[0], 1), v[1]) for k, v in sorted(by_state.items())])
    write_rows("nursing_home_status.csv", ["period", "file", "result", "facility_days"], status)
    log("Nursing homes total: %d files read, %d chain and week rows" % (sum(1 for s in status if s[2] == "ok"), len(rolled)))


def main():
    os.makedirs(OUT, exist_ok=True)
    open(os.path.join(OUT, "run_log.txt"), "w").close()
    log("Start.")
    for name, fn in (("MA enrollment", pull_ma), ("Nursing homes", pull_nursing_homes)):
        try:
            fn()
        except Exception as e:
            log("%s block FAILED: %s" % (name, str(e)[:160]))
    log("Done in %d seconds." % int(time.time() - T0))
    return 0


if __name__ == "__main__":
    sys.exit(main())
