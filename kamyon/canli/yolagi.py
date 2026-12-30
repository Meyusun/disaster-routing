"""Yol agi: ayni OSM verisinden (5 Subat 2023) iki gosterim.

  graf()    dr/routing.py'nin yol grafi (UTM): kapatma kurali S7 bunun ustunde calisir
  harita()  beyin/harita.py'nin serit haritasi (yerel eksen): tirin surdugu ve CARLA'nin kurdugu yol
Hasar bilgisi icermez.
"""
import functools
import os

import numpy as np

from canli import alan as A

PAY = 150.0                                                 # yol agi alandan bu kadar tasar (kenar kavsaklari kirpilmasin)
OSM = os.path.join(A.VERI, "osm")
XODR = os.path.join(A.VERI, "harita", "canli.xodr")


def _post(url, data):
    import requests
    return requests.post(url, data=data, timeout=200, headers={"User-Agent": "python-requests"})


def _ham():
    """OSM verisini (gerekirse) indirir. -> osmnx grafi (derece)"""
    import osmnx as ox
    from dr.overpass import overpass_yonlendir
    with overpass_yonlendir(A.TARIH, onbellek=OSM, post=_post, osmnx_onbellegi=False):
        return ox.graph_from_bbox(A.kutu_derece(PAY), network_type="drive")


def osm_dosyasi():
    L = [f for f in os.listdir(OSM) if f.endswith(".json")] if os.path.isdir(OSM) else []
    if not L:
        _ham()
        L = [f for f in os.listdir(OSM) if f.endswith(".json")]
    if len(L) != 1:
        raise RuntimeError("veri/canli/osm icinde tek dosya beklenir: %s" % L)
    return os.path.join(OSM, L[0])


@functools.lru_cache(maxsize=1)
def graf():
    """Hasarsiz yol grafi (UTM metre); dr.routing.load_graph ile ayni adimlar. Kullanan KOPYA almali."""
    import osmnx as ox
    G = ox.project_graph(_ham(), to_crs=A.UTM)
    G.graph["osm_tarih"] = A.TARIH
    return ox.truncate.largest_component(G, strongly=True)


def xodr_yap():
    """OSM -> OpenDRIVE (hazir_kod/osm_xodr.py). Kutu 3 km: ceviricinin 1,6 km siniri kirpilmamis harita icindi; burada kutuya kirpiliyor."""
    from beyin.haritalar import donusturucu
    if os.path.exists(XODR):
        return open(XODR, encoding="utf-8").read()
    ox = donusturucu()
    os.makedirs(os.path.dirname(XODR), exist_ok=True)
    w, s, e, n = A.kutu_derece()
    ox.osm_yaz(osm_dosyasi(), XODR[:-5] + ".osm", (s, w, n, e))
    x = ox.cevir(XODR[:-5] + ".osm", *A.MERKEZ)
    with open(XODR + ".yarim", "w", encoding="utf-8") as f:
        f.write(x)
    os.replace(XODR + ".yarim", XODR)
    return x


class _Egim:
    """np.gradient(S, IZGARA)[eksen]'in yalniz istenen noktalarda hesaplanan hali: 6 buyuk dizi bellekte ve diskte tutulmaz."""

    def __init__(self, S, eksen, adim):
        self.S, self.e, self.h = S, eksen, adim

    def __getitem__(self, q):
        i, j = np.asarray(q[0]), np.asarray(q[1])
        k, n = (i, self.S.shape[0]) if self.e == 0 else (j, self.S.shape[1])
        a, b = np.maximum(k - 1, 0), np.minimum(k + 1, n - 1)
        u, v = (self.S[b, j], self.S[a, j]) if self.e == 0 else (self.S[i, b], self.S[i, a])
        return (u.astype("float32") - v.astype("float32")) / ((b - a) * self.h)


def _hafiflet(h, klasor):
    """Yol kenarina uzaklik alanlari 16 bit sayiyla (yol kenarinda < 1 mm, 8 m'de 4 mm hata) ayri dosyada; surecler ayni bellegi paylasir."""
    from beyin.harita import IZGARA
    for ad in ("sdf", "_ust", "_alt"):
        yol = os.path.join(klasor, "alan_%s.npy" % ad.strip("_"))
        A_ = getattr(h, ad)
        if isinstance(A_, tuple):
            A_ = A_[0]
        if A_ is not None:
            np.save(yol + ".yarim.npy", np.clip(A_, -60, 60).astype("float16"))
            os.replace(yol + ".yarim.npy", yol)
        S = np.load(yol, mmap_mode="r")
        gx, gy = _Egim(S, 1, IZGARA), _Egim(S, 0, IZGARA)
        if ad == "sdf":
            h.sdf, h.gx, h.gy = S, gx, gy
        else:
            setattr(h, ad, (S, gx, gy))
    return h


@functools.lru_cache(maxsize=1)
def harita():
    """Serit haritasi. Ilk kurulus ~2 dakika; sonucu veri/canli/harita/ altinda tutulur (harita.pkl + alan_*.npy, yaklasik 1 GB; yalniz bu program yazar)."""
    import copy
    import glob
    import hashlib
    import pickle
    from beyin.harita import Harita
    x, klasor = xodr_yap(), os.path.dirname(XODR)
    oz, yol = hashlib.sha1(x.encode()).hexdigest(), os.path.join(klasor, "harita.pkl")
    if os.path.exists(yol):
        with open(yol, "rb") as f:
            o, h = pickle.load(f)
        if o == oz:
            h.xodr = x
            return _hafiflet(h, klasor)
    h = Harita(x, "canli", izdusum=A.IZDUSUM, onbellek=klasor)
    h.disari_ust(np.zeros((1, 2)))                          # konum duzeltmesinin kullandigi iki ek alan
    h.disari_alt(np.zeros((1, 2)))
    _hafiflet(h, klasor)
    q = copy.copy(h)
    q.sdf = q.gx = q.gy = q._ust = q._alt = q.xodr = None
    with open(yol + ".yarim", "wb") as f:
        pickle.dump((oz, q), f, protocol=4)
    os.replace(yol + ".yarim", yol)
    for f in glob.glob(os.path.join(klasor, "yuzey_*.npz")):       # ayni alanlarin sikistirilmis ara kopyasi
        os.remove(f)
    return h


def xodr_carla():
    """CARLA'da kurulacak yol: xodr_yap() ile ayni, yalniz SURUS SERIDININ USTUNE tasan kaldirimlar o aralikta kaldirilmis.

    Cevirici, kavsakta bir baglanti yolunun 15 cm yuksek kaldirimini oteki baglantinin seridinin ustune koyabiliyor (kaldirimlarin ~%2'si). Gercekte yoktur;
    tirin lidari hakli olarak engel gorur ve yolu kapali bildirirdi. Serit haritasi (rota, surucu, hakem) degismez."""
    import re
    yol = XODR[:-5] + "_carla.xodr"
    if os.path.exists(yol) and os.path.getmtime(yol) > os.path.getmtime(XODR):
        return open(yol, encoding="utf-8").read()
    x, h, P = xodr_yap(), harita(), {}
    for p in h.parcalar:
        P.setdefault(p.anahtar[0], []).append(p)
    say = [0, 0.0]

    def duzelt(m):
        g = m.group(0)
        no, uz = int(m.group("id")), float(m.group("uz"))
        L = re.findall(r'<lane id="(-?\d+)" type="(\w+)"', g)
        K = [int(i) for i, t in L if t == "sidewalk"]
        p = next((q for q in P.get(no, ()) if K and q.anahtar[2] == max(K) + 1), None)
        if p is None or len(p.xy) < 2:
            return g
        n = np.c_[np.sin(p.aci), -np.cos(p.aci)]            # sag
        T = np.stack([p.xy + n * (p.gen / 2 + e) for e in (0.5, 1.0, 1.5, 2.0, 2.5)], 1)
        k = h.disari_alt(T).min(1) < -0.3
        if not k.any():
            return g
        s = p.s / max(p.uz, 1e-6) * uz
        W, i = [], 0
        while i < len(k):
            if k[i]:
                j = i
                while j + 1 < len(k) and k[j + 1]:
                    j += 1
                a, b = max(0.0, float(s[i]) - 2.5), min(uz, float(s[j]) + 2.5)
                if W and a <= W[-1][1] + 1.0:
                    W[-1][1] = b
                else:
                    W.append([a, b])
                i = j
            i += 1
        say[0] += 1
        say[1] += sum(b - a for a, b in W)
        kay = lambda o, a: '<width sOffset="%.3f" a="%.2f" b="0.00" c="0.00" d="0.00"/>' % (o, a)
        en = "" if W[0][0] <= 0.01 else kay(0.0, 2.8)
        for a, b in W:
            en += kay(0.0 if a <= 0.01 else a, 0.0) + (kay(b, 2.8) if b < uz - 0.05 else "")
        # CARLA duz seridin yalniz iki ucunu cizer, aradaki genislik degisimini gormez: duz cizgi, 70 m'de 0,6 mm sapan bir yay olarak yazilir
        g = re.sub(r"<line\s*/>", '<arc curvature="0.000001"/>', g)
        return re.sub(r'(<lane id="-?\d+" type="sidewalk".*?)<width [^>]*/>', lambda q: q.group(1) + en, g, count=1, flags=re.S)
    x = re.sub(r'<road name="[^"]*" length="(?P<uz>[\d.]+)" id="(?P<id>\d+)" junction="-?\d+">.*?</road>', duzelt, x, flags=re.S)
    with open(yol + ".yarim", "w", encoding="utf-8") as f:
        f.write(x)
    os.replace(yol + ".yarim", yol)
    print("kaldirimi kesilen yol %d, toplam %.0f m" % (say[0], say[1]), flush=True)
    return x
