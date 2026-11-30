#!/usr/bin/env python3
"""Pobiera NMT 1 m (PL-EVRF2007-NH) z usługi WCS GUGiK/Geoportal dla obwiedni GeoJSON (EPSG:2180),
skleja kafle, przycina do obwiedni i zapisuje ASC (gzip) + raport.

Użycie: python scripts/pobierz_nmt.py obwiednie/NAZWA.geojson [katalog_wyjściowy]
"""
import gzip, io, json, math, sys, time
from pathlib import Path

import numpy as np
import requests
import shapely
from shapely.geometry import shape

WCS = "https://mapy.geoportal.gov.pl/wss/service/PZGIK/NMT/GRID1/WCS/DigitalTerrainModel"
COV = "DTM_PL-EVRF2007-NH"
KAFEL = 500       # m, bok kafla jednego zapytania (serwer wolny przy dużych)
ZAKLADKA = 2      # m
ND = -9999.0


def zapytanie(e0, n0, e1, n1):
    p = dict(SERVICE="WCS", VERSION="1.0.0", REQUEST="GetCoverage", FORMAT="image/x-aaigrid",
             COVERAGE=COV, CRS="EPSG:2180", RESPONSE_CRS="EPSG:2180",
             BBOX=f"{e0},{n0},{e1},{n1}", WIDTH=e1 - e0, HEIGHT=n1 - n0)
    for proba in range(5):
        t = time.time()
        try:
            r = requests.get(WCS, params=p, timeout=(20, 300))
            if r.status_code == 200 and r.content[:5].lower() == b"ncols":
                return r.content, r.url, "OK"
            info = f"HTTP {r.status_code}: {r.text[:300]!r}"
        except Exception as ex:  # noqa: BLE001
            info = f"{type(ex).__name__}: {ex}"
        print(f"  próba {proba + 1}: {info} ({time.time() - t:.0f} s)", flush=True)
        time.sleep(5 * (proba + 1))
    return None, None, info


def czytaj_asc(b):
    f = io.StringIO(b.decode("ascii", "replace"))
    h = {}
    while True:
        poz = f.tell()
        line = f.readline()
        k = line.split()
        if k and k[0].lower() in ("ncols", "nrows", "xllcorner", "yllcorner", "xllcenter", "yllcenter",
                                  "cellsize", "nodata_value", "dx", "dy"):
            h[k[0].lower()] = float(k[1])
        else:
            f.seek(poz)
            break
    nc, nr = int(h["ncols"]), int(h["nrows"])
    cs = h.get("cellsize", h.get("dx"))
    a = np.loadtxt(f, dtype=np.float64).reshape(nr, nc)
    x0 = h["xllcorner"] if "xllcorner" in h else h["xllcenter"] - cs / 2
    y0 = h["yllcorner"] if "yllcorner" in h else h["yllcenter"] - cs / 2
    a[a == h.get("nodata_value", ND)] = np.nan
    return a, x0, y0, cs


def diagnoza():
    for u in (WCS + "?SERVICE=WCS&REQUEST=GetCapabilities&VERSION=1.0.0", "https://www.geoportal.gov.pl/"):
        t = time.time()
        try:
            r = requests.get(u, timeout=(15, 30))
            print(f"diagnoza {u}: HTTP {r.status_code}, {len(r.content)} B, {time.time() - t:.1f} s", flush=True)
        except Exception as ex:  # noqa: BLE001
            print(f"diagnoza {u}: {type(ex).__name__}: {ex} ({time.time() - t:.1f} s)", flush=True)
    try:
        print("IP runnera:", requests.get("https://ipinfo.io/json", timeout=10).json().get("country"), flush=True)
    except Exception:  # noqa: BLE001
        pass


def main():
    diagnoza()
    src = Path(sys.argv[1])
    out = Path(sys.argv[2] if len(sys.argv) > 2 else "nmt")
    out.mkdir(parents=True, exist_ok=True)
    nazwa = src.stem
    P = shapely.unary_union([shape(f["geometry"]) for f in json.load(open(src))["features"]])
    E0, N0, E1, N1 = (math.floor(P.bounds[0]), math.floor(P.bounds[1]),
                      math.ceil(P.bounds[2]), math.ceil(P.bounds[3]))
    W, H = E1 - E0, N1 - N0
    G = np.full((H, W), np.nan)
    log = [f"Obwiednia: {src}  zakres EPSG:2180 E {E0}-{E1}, N {N0}-{N1} ({W}x{H} m)", ""]
    ok = bledy = 0
    for e in range(E0, E1, KAFEL):
        for n in range(N0, N1, KAFEL):
            b = (max(e - ZAKLADKA, E0), max(n - ZAKLADKA, N0), min(e + KAFEL + ZAKLADKA, E1), min(n + KAFEL + ZAKLADKA, N1))
            if not P.intersects(shapely.box(*b)):
                continue
            dane, url, info = zapytanie(*b)
            log.append(f"kafel {b}: {info}")
            print(log[-1], flush=True)
            if dane is None:
                bledy += 1
                continue
            a, x0, y0, cs = czytaj_asc(dane)
            if abs(cs - 1) > 1e-6:
                log.append(f"  uwaga: cellsize={cs}, oczekiwano 1 m")
            nr, nc = a.shape
            c0 = int(round(x0 - E0)); r0 = int(round(N1 - (y0 + nr * cs)))
            rs, cs_ = slice(max(r0, 0), min(r0 + nr, H)), slice(max(c0, 0), min(c0 + nc, W))
            sub = a[rs.start - r0:rs.stop - r0, cs_.start - c0:cs_.stop - c0]
            dst = G[rs, cs_]
            m = ~np.isnan(sub)
            dst[m] = sub[m]
            ok += 1
    # przycięcie do obwiedni (środki komórek)
    xx = E0 + 0.5 + np.arange(W)
    yy = N1 - 0.5 - np.arange(H)
    X, Y = np.meshgrid(xx, yy)
    G[~shapely.contains_xy(P, X, Y)] = np.nan
    wewn = shapely.contains_xy(P, X, Y).sum()
    brak = int(np.isnan(G).sum() - (G.size - wewn))
    log += ["", f"Kafle pobrane: {ok}, błędy: {bledy}",
            f"Komórek w obwiedni: {wewn}, bez danych: {brak} ({100 * brak / max(wewn, 1):.2f} %)"]
    if ok:
        log.append(f"Wysokości: min {np.nanmin(G):.2f}, max {np.nanmax(G):.2f} m (PL-EVRF2007-NH)")
        plik = out / f"{nazwa}_NMT1m_EPSG2180.asc.gz"
        with gzip.open(plik, "wt", compresslevel=9) as f:
            f.write(f"ncols {W}\nnrows {H}\nxllcorner {E0}\nyllcorner {N0}\ncellsize 1\nNODATA_value {ND:g}\n")
            np.savetxt(f, np.where(np.isnan(G), ND, G), fmt="%.2f")
        log.append(f"Zapisano: {plik} ({plik.stat().st_size / 1e6:.1f} MB)")
    (out / f"{nazwa}_raport.txt").write_text("\n".join(log) + "\n", encoding="utf-8")
    print("\n".join(log))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
