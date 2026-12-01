#!/usr/bin/env python3
"""Skorowidze arkuszy NMT (Geoportal, WFS) dla zakresu: wszystkie warstwy z GetCapabilities obu usług (EVRF2007, KRON86),
GetFeature z BBOX (WGS84, kolejność lat,lon), wszystkie atrybuty arkuszy (m.in. data / aktualność / rok pozyskania).
Użycie: python scripts/skorowidze_nmt.py lat_min lon_min lat_max lon_max nazwa [katalog]"""
import json, sys, time, xml.etree.ElementTree as ET
from pathlib import Path
import requests
US = {'EVRF2007': 'https://mapy.geoportal.gov.pl/wss/service/PZGIK/NumerycznyModelTerenuEVRF2007/WFS/Skorowidze',
      'KRON86': 'https://mapy.geoportal.gov.pl/wss/service/PZGIK/NumerycznyModelTerenuKRON86/WFS/Skorowidze'}
la0, lo0, la1, lo1 = map(float, sys.argv[1:5]); nazwa = sys.argv[5]; out = Path(sys.argv[6] if len(sys.argv) > 6 else 'nmt'); out.mkdir(exist_ok=True)
def get(url, **p):
    for k in range(5):
        try:
            r = requests.get(url, params=p, timeout=(20, 300))
            if r.status_code == 200: return r.content
            print('  HTTP', r.status_code, r.text[:200], flush=True)
        except Exception as ex: print('  ', type(ex).__name__, ex, flush=True)
        time.sleep(5 * (k + 1))
    return None
loc = lambda t: t.split('}')[-1]
WYN = {}
for nm, url in US.items():
    cap = get(url, SERVICE='WFS', REQUEST='GetCapabilities', VERSION='2.0.0')
    if cap is None: WYN[nm] = 'brak odpowiedzi GetCapabilities'; continue
    T = [e.text for e in ET.fromstring(cap).iter() if loc(e.tag) == 'Name' and e.text and ':' in e.text]
    print(nm, 'warstwy:', T, flush=True); WYN[nm] = {}
    for tn in T:
        x = get(url, SERVICE='WFS', REQUEST='GetFeature', VERSION='2.0.0', TYPENAMES=tn, COUNT=500,
                SRSNAME='urn:ogc:def:crs:EPSG::4326', BBOX=f'{la0},{lo0},{la1},{lo1},urn:ogc:def:crs:EPSG::4326')
        if x is None: WYN[nm][tn] = 'brak odpowiedzi'; continue
        root = ET.fromstring(x); feats = []
        for m in root.iter():
            if loc(m.tag) in ('member', 'featureMember'):
                for f in m:
                    a = {}
                    for p in f:
                        if len(p) == 0 and p.text and p.text.strip(): a[loc(p.tag)] = p.text.strip()
                    feats.append(a)
        WYN[nm][tn] = feats; print(' ', tn, len(feats), 'arkuszy', feats[:2], flush=True)
(out / f'{nazwa}_skorowidze_NMT.json').write_text(json.dumps(WYN, ensure_ascii=False, indent=1), encoding='utf-8')
