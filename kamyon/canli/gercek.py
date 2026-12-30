"""3B dunyanin GERCEGI: bilinen yikik binalar + rastgele ya da elle konan engeller. YALNIZ surucu surecinde (canli/surus.py) kullanilir.

Rota tarafi (canli/rota.py, model.py, sunucu.py) bu dosyayi ICE AKTARMAZ (canli/tests/test_ayrim.py). Enkaz modelin isaretlerinden KONMAZ.
Varsayim: bilinen yikik binanin enkazi her yone 9,4 m yayilir (S7 kuralindaki deger; sim_carla/maras sahnesiyle ayni).
"""
import functools
import json
import math
import os

import numpy as np

from canli import alan as A

DOSYA = os.path.join(A.KOK, "veri", "maras_gercek_yikik.geojson")
BILINEN = (36.924215, 37.575396, 36.935783, 37.584603)      # listenin eksiksiz sayildigi 1 km'lik kare (batı, güney, doğu, kuzey)
ENKAZ_M = 9.4
TUR = {"dar": "Enkaz, yanından geçilir", "kapali": "Enkaz, yolu kapatır", "yuruyen": "Yürüyen insan", "yatan": "Yerde yatan insan"}
GECIT = {"tir": (3.95, 4.6), "kucuk": (3.7, 4.6)}           # gecilebilen enkazin biraktigi bosluk (m): arac eni + 2 x 0,4 m paydan genis


def _yerel(lonlat):
    x, y = A.cevir("EPSG:4326", A.IZDUSUM).transform(*np.asarray(lonlat, float).reshape(-1, 2).T)
    return np.c_[x, y]


@functools.lru_cache(maxsize=1)
def yikik():
    """Bilinen gercek yikik binalar (yerel eksen)."""
    from shapely.geometry import Polygon, shape
    L = []
    for f in json.load(open(DOSYA, encoding="utf-8"))["features"]:
        g = shape(f["geometry"])
        for p in getattr(g, "geoms", [g]):
            q = Polygon(_yerel(np.array(p.exterior.coords)[:, :2])).buffer(0)
            if q.area >= 15:                                # 0,1 m2'lik kirintilar bina degil
                L += [z for z in getattr(q, "geoms", [q])]
    return L


@functools.lru_cache(maxsize=1)
def bilinen_alan():
    from shapely.geometry import Polygon
    w, s, e, n = BILINEN
    return Polygon(_yerel([(w, s), (e, s), (e, n), (w, n)]))


def enkaz(h):
    """Yikik binalardan yola tasan yiginlar (araclar/maras.enkaz ile ayni yontem). -> [(N,2)]"""
    from shapely import Point
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    r, E = np.random.default_rng(6), []
    for p in yikik():
        c = np.array(p.buffer(ENKAZ_M, quad_segs=3).exterior.coords)[:-1]
        ic = np.array([p.exterior.interpolate(p.exterior.project(Point(z))).coords[0] for z in c])
        E.append(Polygon(ic + (c - ic) * r.uniform(0.93, 1.0, len(c))[:, None]).buffer(0).union(p))
    U = unary_union(E)
    return [np.array(g.exterior.simplify(0.15).coords)[:-1] for g in getattr(U, "geoms", [U]) if h.disari(np.array(g.exterior.segmentize(1.0).coords)).min() < 0.5]


# ---------------------------------------------------------------- engeller
def _uygun_yer(h, xy, s, i, E, konan, bas=35.0, son=25.0):
    """Rota noktasinda engel yeri: duz seritte, kavsaktan 8 m uzak, uclardan ve enkazdan uzak. -> (x, y, aci, sag, sol) ya da None"""
    from araclar.senaryo import yol_araligi
    from shapely.geometry import Point
    if not bas < s[i] < s[-1] - son:
        return None
    t = xy[min(i + 2, len(xy) - 1)] - xy[max(i - 2, 0)]
    q = h.bul(*xy[i], math.atan2(t[1], t[0]), kavsak=False, yari=2.5)
    if q is None:
        return None
    p = h.parcalar[q[0]]
    if p.s[q[1]] < 8 or p.uz - p.s[q[1]] < 8:
        return None
    x, y, a = float(p.xy[q[1]][0]), float(p.xy[q[1]][1]), float(p.aci[q[1]])
    if any(math.dist((x, y), k["yer"][:2]) < 45 for k in konan) or any(g.distance(Point(x, y)) < 14 for g in E):
        return None
    sag, sol = yol_araligi(h, x, y, a)
    return (x, y, a, sag, sol) if sol - sag < 18 else None


def engel(tur, yer, arac, r):
    """Tek engel tanimi (tekrarlanabilir: r'den baska rastlantı yok)."""
    from araclar.senaryo import engel_yap
    x, y, a, sag, sol = yer
    d = {"tur": tur, "yer": [round(x, 3), round(y, 3), round(a, 5)], "ad": TUR[tur]}
    if tur in ("dar", "kapali"):
        gen = sol - sag
        if tur == "dar":
            bos = float(r.uniform(*GECIT[arac]))
            if gen - bos < 0.8:
                return None                                 # yol dar: yanindan gecilen enkaz sigmaz
            sagda = sag + (gen - bos) > -1.0 or r.random() < 0.7
            d0, d1 = (sag - 0.2, sol - bos) if sagda else (sag + bos, sol + 0.2)
        else:
            bos, (d0, d1) = 0.0, (sag - 0.3, sol + 0.3)
        d["poligon"] = np.round(engel_yap(r, x, y, a, d0, d1, "moloz"), 3).tolist()
        d["bosluk"] = round(bos, 2)
    elif tur == "yuruyen":
        d.update(yan=-1 if r.random() < 0.5 else 1, hiz=round(float(r.uniform(1.0, 1.6)), 2), tetik=round(float(r.uniform(18, 30)), 1), kisi=int(r.integers(1, 40)), aralik=[round(sag, 2), round(sol, 2)])
    else:
        # yatan insan bir yanda; oteki yanda tir gecebilecek kadar yer varsa gecilir, yoksa surucu bildirir
        d.update(yan=round(float(r.uniform(sag + 0.9, min(sag + 1.8, sol - 0.9)) if r.random() < 0.7 else r.uniform(max(sol - 1.8, sag + 0.9), sol - 0.9)), 2), don=round(float(r.uniform(0, math.pi)), 3), kisi=int(r.integers(1, 40)))
    return d


def rastgele(h, xy, arac, tohum, E=()):
    """Rota uzerinde 2-4 rastgele engel. Ayni rota + ayni tohum = ayni engeller."""
    from shapely.geometry import Polygon
    if 70000 <= tohum <= 79999:
        raise ValueError("70000-79999 tohumları yasak")
    r, L = np.random.default_rng([6, tohum]), []
    xy = np.asarray(xy, float)
    s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
    E, n = [Polygon(e).buffer(0) for e in E], int(r.integers(2, 5))
    for _ in range(600):
        if len(L) == n:
            break
        yer = _uygun_yer(h, xy, s, int(r.integers(0, len(xy))), E, L)
        if yer is None:
            continue
        # yolu kapatan en cok 1 tane: cogu yolculukta yeniden rota bir kez denensin
        tur = str(r.choice(["dar", "kapali", "yuruyen", "yatan"], p=[0.35, 0.2, 0.25, 0.2]))
        if tur == "kapali" and any(k["tur"] == "kapali" for k in L):
            tur = "yuruyen"
        d = engel(tur, yer, arac, r)
        if d:
            L.append(d)
    return L


def elle(h, x, y, tur, arac, tohum=1):
    """Kullanicinin tikladigi yere (en yakin yol) engel."""
    from araclar.senaryo import yol_araligi
    if tur not in TUR:
        raise ValueError("Bilinmeyen engel türü")
    q = h.bul(x, y, yari=25.0, kavsak=False)
    if q is None:
        raise ValueError("Yakında yol yok; yolun üstüne tıkla.")
    p = h.parcalar[q[0]]
    x, y, a = float(p.xy[q[1]][0]), float(p.xy[q[1]][1]), float(p.aci[q[1]])
    d = engel(tur, (x, y, a, *yol_araligi(h, x, y, a)), arac, np.random.default_rng([7, tohum, int(abs(x) * 10), int(abs(y) * 10)]))
    if d is None:
        raise ValueError("Yol burada dar: yanından geçilebilen enkaz sığmıyor. 'Yolu kapatır' seçebilirsin.")
    return d


# ---------------------------------------------------------------- karne
def karne_yollar(G, kapali_kenar):
    """Bilinen yerde modelin kapatmadigi gercek kapali yollar ve bosuna kapattiklari. Iki taraf da ayni S7 kuraliyla olculur.
    G: hasarsiz yol grafi (UTM); kapali_kenar: modelin kapattigi (u, v, k) kumesi."""
    from shapely.ops import transform
    from dr import yol_kapatma as K
    f = A.cevir(A.IZDUSUM, A.UTM).transform
    Y, alan = [transform(f, p) for p in yikik()], transform(f, bilinen_alan())
    kac = yan = ortak = 0
    kac_m = yan_m = 0.0
    for r in K.uygula(G, Y, K.SECENEKLER["S7"]):
        c = r["yol"]["cizgi"]
        if not alan.contains(c.interpolate(0.5, normalized=True)):
            continue
        g, m = bool(r["kapali"]), any(q[:3] in kapali_kenar for q in r["yol"]["kenarlar"])
        ortak += g and m
        if g and not m:
            kac, kac_m = kac + 1, kac_m + c.length
        if m and not g:
            yan, yan_m = yan + 1, yan_m + c.length
    return {"kacirdigi": kac, "kacirdigi_m": round(kac_m), "yanlis": yan, "yanlis_m": round(yan_m), "dogru": int(ortak)}
