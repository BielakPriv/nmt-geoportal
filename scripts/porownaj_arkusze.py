#!/usr/bin/env python3
"""Który rocznik NMT zwraca WCS? Porównanie mozaiki WCS (nmt/*_NMT1m_EPSG2180.asc.gz) z arkuszami z opendata (różne lata) w punktach wspólnych."""
import gzip, io, json, sys, zipfile, time
import numpy as np, requests
def asc(b):
    f = io.StringIO(b.decode('ascii', 'replace')); h = {}
    while True:
        p = f.tell(); k = f.readline().split()
        if k and k[0].lower() in ('ncols', 'nrows', 'xllcorner', 'yllcorner', 'xllcenter', 'yllcenter', 'cellsize', 'nodata_value'): h[k[0].lower()] = float(k[1])
        else: f.seek(p); break
    a = np.loadtxt(f).reshape(int(h['nrows']), int(h['ncols'])); cs = h['cellsize']
    x0 = h['xllcorner'] if 'xllcorner' in h else h['xllcenter'] - cs / 2; y0 = h['yllcorner'] if 'yllcorner' in h else h['yllcenter'] - cs / 2
    a[a == h.get('nodata_value', -9999)] = np.nan; return a, x0, y0, cs
M, mx, my, mc = asc(gzip.open(sys.argv[1]).read()); MR = M.shape[0]
L = json.load(open(sys.argv[2])); OUT = []
for it in L:
    try:
        r = requests.get(it['url'], timeout=(20, 600)); b = r.content
        if it['url'].endswith('.zip'):
            z = zipfile.ZipFile(io.BytesIO(b)); n = [x for x in z.namelist() if x.lower().endswith('.asc')]
            if not n: OUT.append(dict(it, wynik='zip bez .asc: %s' % z.namelist()[:3])); continue
            b = z.read(n[0])
        if b[:5].lower() != b'ncols': OUT.append(dict(it, wynik='nie ASC (%s)' % b[:40])); continue
        A, x0, y0, cs = asc(b); nr, nc = A.shape
        # środki komórek arkusza → indeksy mozaiki
        jj, ii = np.mgrid[0:nr:2, 0:nc:2]; X = x0 + (ii + 0.5) * cs; Y = y0 + (nr - jj - 0.5) * cs
        ci = np.floor(X - mx).astype(int); ri = (MR - 1 - np.floor(Y - my)).astype(int)
        ok = (ci >= 0) & (ri >= 0) & (ci < M.shape[1]) & (ri < MR)
        print('  arkusz', A.shape, 'X', x0, x0 + nc * cs, 'Y', y0, y0 + nr * cs, 'dane', int((~np.isnan(A)).sum()), '| mozaika X', mx, mx + M.shape[1], 'Y', my, my + MR, '| wspólne', int(ok.sum()), 'mozaika nie-NaN', int((~np.isnan(M[ri[ok], ci[ok]])).sum()) if ok.any() else 0, flush=True)
        d = A[jj[ok], ii[ok]] - M[ri[ok], ci[ok]]; d = d[~np.isnan(d)]
        res = dict(n=int(len(d)))
        if len(d): res.update(mediana=round(float(np.median(d)), 3), sr_bezwzgl=round(float(np.mean(np.abs(d))), 3), do_2cm=round(100 * float(np.mean(np.abs(d) < 0.02)), 1), do_10cm=round(100 * float(np.mean(np.abs(d) < 0.10)), 1))
        OUT.append(dict(it, wynik=res, naglowek=dict(x0=x0, y0=y0, cs=cs)))
    except Exception as ex:
        OUT.append(dict(it, wynik='%s: %s' % (type(ex).__name__, ex)))
    print(OUT[-1], flush=True)
json.dump(OUT, open(sys.argv[3], 'w'), ensure_ascii=False, indent=1)
