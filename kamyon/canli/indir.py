"""Alanin girdilerini indirir: Maxar goruntuleri, Microsoft bina yerleri, OSM yollari (5 Subat 2023). Hasar bilgisi INDIRILMEZ.

  python -m canli.indir            hepsi (var olan yeniden indirilmez)
Goruntuler: Maxar Open Data (CC BY-NC 4.0). Yollar: OpenStreetMap (ODbL). Binalar: Microsoft (ODbL).
Istekler yalniz koordinat, tarih ve dosya adi icerir.
"""
import json
import os
import sys
import time

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A

KATALOG = "https://raw.githubusercontent.com/opengeos/maxar-open-data/master/datasets/Kahramanmaras-turkey-earthquake-23.geojson"
UA = {"User-Agent": "python-requests"}


def katalog():
    import requests
    yol = os.path.join(A.VERI, "indir", "katalog.geojson")
    if not os.path.exists(yol):
        os.makedirs(os.path.dirname(yol), exist_ok=True)
        r = requests.get(KATALOG, timeout=120, headers=UA)
        r.raise_for_status()
        open(yol, "wb").write(r.content)
    return json.load(open(yol, encoding="utf-8"))["features"]


def _bloklar(url, w):
    """GeoTIFF'in ham JPEG karolarini indirip OpenCV (libjpeg) ile cozer; w: (sutun, satir, en, boy). -> (3, boy, en)

    rasterio'nun pip paketindeki GDAL 3.10.3 renk kanalini baska cozuyor (en cok 15 gri duzey); model kaydi standart cozucuyle yapilmisti.
    Bu fark 1 km'de 85 isaretin 7'sini degistiriyordu (KESIF6.md, c)."""
    import cv2
    import rasterio
    import requests
    from concurrent.futures import ThreadPoolExecutor
    c0, r0, W, H = w
    out = np.zeros((H, W, 3), np.uint8)
    with rasterio.open(url) as s:
        n, tab = s.block_shapes[0][0], bytes.fromhex(s.get_tag_item("JPEGTABLES", "TIFF", bidx=1))
        L = []
        for by in range(max(r0, 0) // n, (min(r0 + H, s.height) - 1) // n + 1):
            for bx in range(max(c0, 0) // n, (min(c0 + W, s.width) - 1) // n + 1):
                of, sz = (s.get_tag_item("BLOCK_%s_%d_%d" % (k, bx, by), "TIFF", bidx=1) for k in ("OFFSET", "SIZE"))
                if of and sz and int(sz):
                    L.append((bx, by, int(of), int(sz)))
    ses = requests.Session()

    def al(q):
        bx, by, of, sz = q
        for d in range(4):
            try:
                r = ses.get(url, headers={**UA, "Range": "bytes=%d-%d" % (of, of + sz - 1)}, timeout=60)
                if r.status_code == 206 and len(r.content) == sz:
                    return bx, by, cv2.imdecode(np.frombuffer(tab[:-2] + r.content[2:], np.uint8), cv2.IMREAD_COLOR)[:, :, ::-1]
            except requests.RequestException:
                pass
            time.sleep(1 + d)
        raise RuntimeError("karo indirilemedi: %s %d %d" % (url, bx, by))
    with ThreadPoolExecutor(12) as ex:
        for bx, by, k in ex.map(al, L):
            y, x = by * n - r0, bx * n - c0
            y0, y1, x0, x1 = max(y, 0), min(y + n, H), max(x, 0), min(x + n, W)
            out[y0:y1, x0:x1] = k[y0 - y:y1 - y, x0 - x:x1 - x]
    return np.moveaxis(out, -1, 0)


def parcalar(cekim, kutu):
    """Ayni cekimin `kutu`yu (UTM) kesen karolari, ortak pencerede. -> [(quadkey, (3,h,w))], profil"""
    import rasterio
    from rasterio.windows import Window, from_bounds
    from shapely.geometry import box, shape
    k = box(*A.cevir(A.UTM, "EPSG:4326").transform_bounds(*kutu))
    F = [f for f in katalog() if f["properties"]["catalog_id"] == cekim[1] and f["properties"]["proj:epsg"] == 32637 and shape(f["geometry"]).intersects(k)]
    out, prof = [], None
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY=4, GDAL_HTTP_RETRY_DELAY=2):
        for f in sorted(F, key=lambda f: f["properties"]["quadkey"]):
            url = f["properties"]["visual"]
            with rasterio.open(url) as s:
                n = int(round((kutu[2] - kutu[0]) / s.res[0])), int(round((kutu[3] - kutu[1]) / s.res[1]))
                w = from_bounds(*kutu, s.transform).round_offsets()
                w = Window(w.col_off, w.row_off, *n)
                if prof is None:
                    prof = dict(driver="GTiff", width=n[0], height=n[1], count=3, dtype="uint8", crs=s.crs, transform=s.window_transform(w), compress="deflate", tiled=True, photometric="RGB")
            out.append((f["properties"]["quadkey"], _bloklar(url, (int(w.col_off), int(w.row_off), *n))))
    return out, prof


def birlestir(P):
    """Bos (0,0,0) pikseller sonraki parcadan doldurulur (scripts/kontrol_sahasi.py ile ayni)."""
    out = P[0].copy()
    for p in P[1:]:
        bos = (out == 0).all(0)
        out[:, bos] = p[:, bos]
    return out


def yaz(yol, x, prof):
    import rasterio
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with rasterio.open(yol + ".yarim", "w", **prof) as d:
        d.write(x)
    os.replace(yol + ".yarim", yol)


def dikis(P):
    """Iki karonun ortustugu yerde fark ve satir basina gecis: dikis izi var mi? -> sozluk"""
    a, b = P[0][1], P[1][1]
    da, db = (a > 0).any(0), (b > 0).any(0)
    o = da & db
    r = {"yalniz_1": float((da & ~db).mean()), "yalniz_2": float((db & ~da).mean()), "ikisi": float(o.mean()), "hicbiri": float((~da & ~db).mean())}
    if o.any():
        f = np.abs(a.astype(int) - b.astype(int))[:, o]
        r.update(ortusme_ort_fark=float(f.mean()), ortusme_en_buyuk_fark=int(f.max()))
    return r


def goruntuler():
    kay = {}
    for cekim in (A.SONRA, A.ONCE):
        yol = A.goruntu(cekim)
        if os.path.exists(yol):
            continue
        t = time.time()
        P, prof = parcalar(cekim, A.kutu_utm())
        x = birlestir([p for _, p in P])
        q = {"karolar": [q for q, _ in P], "dikis": dikis(P) if len(P) == 2 else None, "bos_piksel_orani": float((x == 0).all(0).mean())}
        if cekim == A.SONRA and q["bos_piksel_orani"] > 1e-4:           # eksik yer ayni gunun oteki cekiminden
            Y, _ = parcalar(A.SONRA_YEDEK, A.kutu_utm())
            x = birlestir([x] + [p for _, p in Y])
            q["yedekten_sonra_bos"] = float((x == 0).all(0).mean())
        yaz(yol, x, prof)
        q["sn"] = round(time.time() - t)
        kay[cekim[1]] = q
        print(cekim, x.shape, q, flush=True)
        json.dump(kay, open(os.path.join(A.VERI, "indir", "goruntu_%s.json" % cekim[1]), "w"), indent=1)
    # model denetimi: eski 1 km'lik kare (scripts/kontrol_sahasi.py ile ayni pencere)
    yol = A.goruntu(A.SONRA_YEDEK, "eski1km")
    if not os.path.exists(yol):
        x, y = A.cevir("EPSG:4326", A.UTM).transform(36.93, 37.58)
        P, prof = parcalar(A.SONRA_YEDEK, (x - 500, y - 500, x + 500, y + 500))
        yaz(yol, birlestir([p for _, p in P]), prof)
        print("eski 1 km", prof["width"], prof["transform"], flush=True)


def binalar():
    if os.path.exists(A.BINA):
        return
    from scripts.bina_haritalari import ms_indir
    fc = ms_indir(A.kutu_derece(330.0))
    json.dump(fc, open(A.BINA + ".yarim", "w"))
    os.replace(A.BINA + ".yarim", A.BINA)
    print("Microsoft bina:", len(fc["features"]), flush=True)


def yollar():
    from canli.yolagi import osm_dosyasi
    print("OSM:", osm_dosyasi(), flush=True)


if __name__ == "__main__":
    for f in (goruntuler, binalar, yollar) if len(sys.argv) < 2 else [globals()[q] for q in sys.argv[1:]]:
        f()
