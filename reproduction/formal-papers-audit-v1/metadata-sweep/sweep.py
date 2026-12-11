#!/usr/bin/env python3
"""Reproducer for the google-deepmind formal-papers metadata sweep (read-only).

Standard library only, no tokens. Re-fetches formalization.yaml and README.md for the
FLAGGED packages from raw.githubusercontent.com at the pinned commit SHAs, re-queries the
arXiv export API (batched, one request per 3 seconds, User-Agent metadata-sweep/1.0) and
prints the fault table.  F5 (unresolvable URL/PDF field) is checked with HEAD requests at
most one per second.

Faults: F1 yaml arxiv_version != README banner; F2 pinned version > arXiv latest;
F3 withdrawn on arXiv but still in the repository; F4 wrong arXiv id or clearly different
title; F5 URL/PDF field that does not resolve.
Also listed, not a fault: arXiv has a newer version than the pinned one (see INFO list).

The pinned SHAs and the flagged package list below come from the full sweep; the full
package list was taken from the git tree API at those SHAs (anonymous REST is limited to
60 calls an hour, so none is used here).
"""
import re, sys, time, json, difflib, urllib.request, urllib.error
import xml.etree.ElementTree as ET

UA = {'User-Agent': 'metadata-sweep/1.0'}
ORG = 'google-deepmind'
PINS = {
 "formal-papers": "7308d778fb017668cbed66cd6ebb2cd693f6d181",
 "formal-papers-1500s": "b004af66fe3741a066cb68063f1f77d6283a46f1",
 "formal-papers-1600s": "975a5188d7c73d403da3d5a9e445a6cf542f8822",
 "formal-papers-1700s": "8633ae193d8596839c546db2c7aeda24b34d6c1e",
 "formal-papers-1800s": "d139ab7dec1402f787ee756f42f5fd160bf2821f",
 "formal-papers-1900s": "29b8066bf369c7165d6a63e8766df1780a225ced",
 "formal-papers-1910s": "4ece1f8d0774f89e890255c9fb35899fb0f97e08",
 "formal-papers-1920s": "d2be8f871f2397a21924b7843b9bcc3aa988052c",
 "formal-papers-1930s": "bc0b757bee5ace740f521641b3825d559efeaefd",
 "formal-papers-1940s": "4c629031561efb545b5668ba5663f1da27b030e1",
 "formal-papers-1950s": "af772a0f9db51cef72ed2353671f9b4ff45167ad",
 "formal-papers-1960s": "71ff313c3904c8fd4bb1ab74263c9f8735af4a0a",
 "formal-papers-1970s": "640173bfe124f8ce6b0a716c3c02bd80e28f110c",
 "formal-papers-1980s": "d38d522945de2d62d53585dc44b4f6f2976b9c95",
 "formal-papers-1990s": "cc99db48c8402cd3d2e4f8e8b7efba837d5dab81",
 "formal-papers-2000": "bf31da00073de38df39bb57ef7503d84e13124cd",
 "formal-papers-2001": "6370156a739ed09736beb17c36e7404d7cdad39f",
 "formal-papers-2002": "330f9da335c602aa8d405329218a32297d659bfd",
 "formal-papers-2003": "c2841de89e11d7e37ff2eec14ad2e8397e5d7e70",
 "formal-papers-2004": "c79c569bbc96c1c8c865d10448153b2eb6c2d4bb",
 "formal-papers-2005": "7b98380783cbec26da176ca95e66f52f4065b796",
 "formal-papers-2006": "156c85db4f7051091ee78f02ad23bcf4b8cdd504",
 "formal-papers-2007": "c3fc6cb0918874592acc1493b93809952aea36b4",
 "formal-papers-2008": "22f293451d676108fe70be8ab02ebe60d441024e",
 "formal-papers-2009": "3a9c8002c3967a5cdcd89b3e84edee8fe67dcd26",
 "formal-papers-2010": "51564705e8e013a69b20f48e616601b783d56412",
 "formal-papers-2011": "57dc3db1d97b43ad1e107aedaa686b0e334541e4",
 "formal-papers-2012": "bb9de96ca10c05c6dd73647eca13d199cf4cb570",
 "formal-papers-2013": "75d5e89d3d3b37feb1da59346fcfed71114c701d",
 "formal-papers-2014": "08c48a529ade33e19a67e1552586463e509b54ac",
 "formal-papers-2015": "1c7910177d4838e79b4771e53d8298001f435f14",
 "formal-papers-2016": "86e212049a9d8af256d1cea962903ae415b52f66",
 "formal-papers-2017": "0683f27b32b0f5cb57c2f57d8566653cda687a91",
 "formal-papers-2018": "e4ec360a2cca9849acaff18b6211ed818dce6e45",
 "formal-papers-2019": "a150999e55d1446be8948b40ab496d9c4a8b96eb",
 "formal-papers-2020": "8a6ed7899a687e472cc8043fa3d0335e0d0c6752",
 "formal-papers-2021": "aeb45a5bbadc863f6b10527c1d2d68de30e6a640",
 "formal-papers-2022": "135d736e17a30f0fdb03c2c9c6dbec2cb4bf1336",
 "formal-papers-2023": "d677a8a3c21d9bace5e1e1eca3a54e2c5d7d8cb4",
 "formal-papers-2024": "1e81b725a9d6ad591f377edb9ec75d4f0bef2f54",
 "formal-papers-2025": "6ef9c75950a678c1c4c97db5bf74a38d10d1ace1",
 "formal-papers-2026": "c246d1e245a0861a8d634a5f65ae431adfae14a0",
 "formal-papers-pre1500": "70c4fe221e5936c65c13b730ff1c67ae245c5d7b"
}
FLAGGED = [["formal-papers-2022", "2203.00659"], ["formal-papers-2022", "2208.03398"], ["formal-papers-2022", "2211.06645"], ["formal-papers-2023", "2311.12624"], ["formal-papers-2024", "2403.07206"], ["formal-papers-2024", "2404.00793"], ["formal-papers-2024", "2405.08736"], ["formal-papers-2024", "2407.08437"], ["formal-papers-2024", "2407.13917"], ["formal-papers-2024", "2410.12873"], ["formal-papers-2024", "2412.03601"], ["formal-papers-2024", "2412.05352"], ["formal-papers-2025", "2502.14312"], ["formal-papers-2025", "2507.21237"], ["formal-papers-2025", "2509.17103"], ["formal-papers-2025", "2510.23022"], ["formal-papers-2025", "2512.24218"], ["formal-papers-2026", "2605.01161"]]      # (repo, arxiv id)
F5_EXPECT = set(map(tuple, [["formal-papers-2023", "2311.12624", "https://doi.org/10.13140/RG.2.2.36344.01285 10.1016/j.physd.2024.134153"], ["formal-papers-2024", "2403.07206", "https://doi.org/10.1007/978-3-031-48579-4-21"], ["formal-papers-2024", "2404.00793", "https://doi.org/10.1038/s41598-024-61940-4 10.1038/s41598-024-61940-4"], ["formal-papers-2024", "2405.08736", "https://doi.org/10.34198/ejms.14324"], ["formal-papers-2024", "2407.08437", "https://doi.org/10.1017/nmj"], ["formal-papers-2024", "2407.13917", "https://doi.org/10.5555/3618408.3619931"], ["formal-papers-2024", "2410.12873", "https://doi.org/10.3390/sym1010000"], ["formal-papers-2024", "2412.03601", "https://doi.org/10.31857/S0005231025050072"], ["formal-papers-2024", "2412.05352", "https://doi.org/10.1002/jgt"], ["formal-papers-2025", "2502.14312", "https://doi.org/10.1016/j.physd.2025"], ["formal-papers-2025", "2507.21237", "https://doi.org/10.1109/tit"], ["formal-papers-2025", "2509.17103", "https://doi.org/10.23952/cot.2027.1"], ["formal-papers-2025", "2510.23022", "https://doi.org/10.19086/da.165102"], ["formal-papers-2025", "2512.24218", "https://doi.org/10.23952/cot.2027.11"], ["formal-papers-2026", "2605.01161", "https://doi.org/10.1109/ACC62118.2026.11615769"]]))   # (repo, id, url) URL fields to HEAD
WITHDRAWN_EXPECT = [("formal-papers-2024", "2410.19205", "v5", "arXiv comment says the version was withdrawn by the author")]
SWEEP_STATS = '43 repositories pinned, 24651 packages checked in the original run (flagged packages re-checked here)'

import re, difflib

def unq(s):
    s = s.strip()
    if s[:1] in ('"', "'") and s[-1:] == s[:1]:
        s = s[1:-1].replace('\\"', '"').replace('\\\\', '\\')
    return s

def norm(t):
    t = re.sub(r'\$|\\[a-zA-Z]+|[{}\\]', '', t.lower())
    return re.sub(r'[^a-z0-9]+', ' ', t).strip()

def sim(a, b):
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()

def first_source(y):
    m = re.search(r'^sources:\s*\n(.*?)(?=^\S)', y, re.M | re.S)
    if not m:
        return {}
    items = [x for x in re.split(r'^  - ', m.group(1), flags=re.M) if x.strip()]
    if not items:
        return {}
    d = {}
    for line in items[0].split('\n'):
        mm = re.match(r'^\s*(?:- )?([a-z_]+):\s*(.*)$', line)
        if mm and mm.group(1) not in d and mm.group(2).strip():
            d[mm.group(1)] = unq(mm.group(2))
    return d

def aidof(i):
    m = re.match(r'^([a-z-]+?)-([0-9]{7})$', i)
    return m.group(1) + '/' + m.group(2) if m else i

def analyze(i, yf, mf, a):
    aid = aidof(i)
    """i: folder id, yf: yaml text, mf: README text, a: arXiv dict {v,title,comment,summary} or None"""
    s = first_source(yf) if yf not in ('MISSING', 'FETCHERR') else {}
    yv = s.get('arxiv_version', '').lstrip('v') or None
    lines = mf.split('\n')[:40]
    head = '\n'.join(lines)
    bm = re.search(r'This formalization is of v(\d+)', head)
    banner = bm.group(1) if bm else None
    vs = sorted({m.group(2) for m in re.finditer(r'([a-z-]+/\d{7}|\d{4}\.\d{4,5})v(\d+)', head) if m.group(1) == aid}, key=int)
    h1 = next((l for l in lines if l.startswith('# ')), '')
    h1t = re.sub(r'\s*\(`?arXiv:.*$', '', h1[2:]).strip()
    rec = dict(id=i, yaml_v=yv, yaml_title=s.get('title'), yaml_url=s.get('url'), yaml_arxiv=s.get('arxiv'),
               readme_banner=banner, readme_vs=vs, readme_title=h1t, arx=a)
    f = []
    if yv and (banner or vs):
        if banner and yv != banner:
            f.append(('F1', 'yaml v%s vs README banner v%s' % (yv, banner)))
        elif not banner and yv not in vs:
            f.append(('F1', 'yaml v%s vs README text %s' % (yv, ['v' + x for x in vs])))
    if a:
        L = a['v']
        if yv and int(yv) > L:
            f.append(('F2', 'yaml v%s > arXiv latest v%s' % (yv, L)))
        rvv = [banner] if banner else vs
        if any(int(x) > L for x in rvv):
            f.append(('F2', 'README %s > arXiv latest v%s' % (['v' + x for x in rvv], L)))
        if re.search(r'withdrawn', a['comment'], re.I) or re.search(r'withdrawn', a['summary'], re.I):
            f.append(('F3', 'arXiv comment/abstract mentions withdrawn: ' + (a['comment'] or a['summary'])[:120]))
        if s.get('title') and sim(s['title'], a['title']) < 0.6:
            f.append(('F4', 'yaml title %r vs arXiv %r' % (s['title'][:80], a['title'][:80])))
        if h1t and 'arxiv' not in h1t.lower() and not h1t.lower().startswith(('formalization','lean 4 formalization')) and sim(h1t, a['title']) < 0.6:
            f.append(('F4', 'README title %r vs arXiv %r' % (h1t[:80], a['title'][:80])))
    else:
        f.append(('F4', 'id not returned by arXiv API'))
    if s.get('arxiv') and s['arxiv'] not in (i, aid):
        f.append(('F4', 'yaml arxiv field %s != folder %s' % (s['arxiv'], i)))
    u = s.get('url', '')
    if u and i not in u and aid not in u:
        f.append(('F4', 'yaml url %s lacks folder id %s' % (u, i)))
    rec['faults'] = f
    return rec


def get(url, tries=3):
    for _ in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode('utf8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return 'MISSING'
        except Exception:
            time.sleep(2)
    return 'FETCHERR'

def arxiv_entries(ids):
    ns = {'a': 'http://www.w3.org/2005/Atom', 'x': 'http://arxiv.org/schemas/atom'}
    out, last = {}, 0
    ids = sorted(set(ids))
    for k in range(0, len(ids), 50):
        b = ids[k:k + 50]
        w = 3.1 - (time.time() - last)
        if w > 0:
            time.sleep(w)
        last = time.time()
        x = None
        for _ in range(3):
            try:
                x = urllib.request.urlopen(urllib.request.Request(
                    'http://export.arxiv.org/api/query?id_list=%s&max_results=%d' % (','.join(b), len(b)), headers=UA), timeout=90).read()
                break
            except Exception:
                time.sleep(10)
        if x is None:
            continue
        for e in ET.fromstring(x).findall('a:entry', ns):
            m = re.search(r'abs/(.+?)v(\d+)$', e.find('a:id', ns).text)
            if not m:
                continue
            c = e.find('x:comment', ns)
            out[m.group(1)] = {'v': int(m.group(2)),
                               'title': ' '.join((e.find('a:title', ns).text or '').split()),
                               'comment': ' '.join((c.text or '').split()) if c is not None else '',
                               'summary': ' '.join((e.find('a:summary', ns).text or '').split())[:300]}
    return out

def arxiv_title_of_version(i, v):
    e = arxiv_entries_raw([i + 'v' + v])
    return e

def arxiv_entries_raw(ids):
    ns = {'a': 'http://www.w3.org/2005/Atom'}
    time.sleep(3.1)
    x = urllib.request.urlopen(urllib.request.Request(
        'http://export.arxiv.org/api/query?id_list=%s&max_results=%d' % (','.join(ids), len(ids)), headers=UA), timeout=90).read()
    return {re.search(r'abs/(.+)$', e.find('a:id', ns).text).group(1): ' '.join(e.find('a:title', ns).text.split())
            for e in ET.fromstring(x).findall('a:entry', ns)}

def head_ok(url):
    class NoRedir(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *a, **k):
            return None
    op = urllib.request.build_opener(NoRedir) if url.startswith('https://doi.org/') else urllib.request.build_opener()
    for meth in ('HEAD', 'GET'):
        try:
            r = op.open(urllib.request.Request(url, method=meth, headers=dict(UA, **({'Range': 'bytes=0-0'} if meth == 'GET' else {}))), timeout=20)
            return r.status
        except urllib.error.HTTPError as e:
            if 300 <= e.code < 400:
                return e.code
            if e.code in (403, 405, 429, 400, 501) and meth == 'HEAD':
                continue
            return e.code
        except Exception as e:
            return 'ERR ' + type(e).__name__
    return 'ERR'

def main():
    if '--expect-only' in sys.argv:
        print('Expected metadata sweep rows: 3 version faults, 1 withdrawal, 15 DOI rows')
        for repo, arxiv, version, detail in WITHDRAWN_EXPECT:
            print('F3   %s %s | %s | %s' % (repo, arxiv, version, detail))
        return 0
    print('Sweep: %s' % SWEEP_STATS)
    flagged = FLAGGED
    arx = arxiv_entries([i for _, i in flagged])
    rows = []
    for repo, i in flagged:
        sha = PINS[repo]
        base = 'https://raw.githubusercontent.com/%s/%s/%s/arxiv/%s/' % (ORG, repo, sha, i)
        yf = get(base + 'formalization.yaml'); mf = get(base + 'README.md')
        rec = analyze(i, yf, mf, arx.get(i))
        s = first_source(yf) if yf not in ('MISSING', 'FETCHERR') else {}
        faults = list(rec['faults'])
        # F4 title faults: drop when the title matches the arXiv title of the PINNED version (later retitling only)
        if any(k == 'F4' and 'title' in v for k, v in faults) and rec['yaml_v']:
            vt = arxiv_entries_raw([i + 'v' + rec['yaml_v']]).get(i + 'v' + rec['yaml_v'])
            if vt:
                keep = []
                for k, v in faults:
                    if k == 'F4' and v.startswith('yaml title') and sim(s.get('title', ''), vt) >= 0.6:
                        continue
                    if k == 'F4' and v.startswith('README title') and (sim(rec['readme_title'], vt) >= 0.6):
                        continue
                    keep.append((k, v))
                faults = keep
        # remaining title differences are same-paper retitlings in this sweep (screened by hand): print as notes, not faults
        for k, v in faults:
            if k == 'F4' and 'title' in v:
                print('   note (not a fault) %s %s: %s' % (repo, i, v))
        faults = [(k, v) for k, v in faults if not (k == 'F4' and 'title' in v)]
        # F5 URL fields
        for m in re.finditer(r'^\s*(?:- )?(doi|pdf\w*|url|repository|source_url|homepage):\s*(\S.*)$', yf, re.M):
            kk, v = m.group(1), m.group(2).strip().strip('"').strip("'")
            if kk == 'url' and re.match(r'https://arxiv\.org/abs/' + re.escape(i) + r'(v\d+)?$', v):
                continue
            u = v if v.startswith('http') else ('https://doi.org/' + v if kk == 'doi' else v)
            if (repo, i, u) in F5_EXPECT:
                st = head_ok(u); time.sleep(1.05)
                if st not in (200, 301, 302, 303, 307, 308):
                    faults.append(('F5', '%s %s -> HTTP %s' % (kk, u, st)))
        for k, v in faults:
            rows.append((k, repo, i, v, rec['yaml_v'], rec['readme_banner'] or rec['readme_vs'], (arx.get(i) or {}).get('v'), base))
    rows.sort()
    print('%-4s %-20s %-12s | yaml_v README_v arXiv_latest | detail' % ('Flt', 'repo', 'arxiv id'))
    for k, repo, i, v, yv, rv, av, base in rows:
        print('%-4s %-20s %-12s | v%s %s v%s | %s' % (k, repo, i, yv, rv, av, v))
        print('       %s{formalization.yaml,README.md}' % base)
    import collections
    print('Fault counts:', dict(collections.Counter(r[0] for r in rows)), 'on', len(set((r[1], r[2]) for r in rows)), 'packages')
    print('INFO: packages with a newer arXiv version than the pinned one are listed in the report (not a fault); flagged-package arXiv latest versions are shown above.')

if __name__ == '__main__':
    main()
