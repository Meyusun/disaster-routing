"""3 x 3 km Kahramanmaras'in CARLA kopyasi: rotanin BUTUN cevresi yola cikmadan yuklenir, yolculuk bitene kadar silinmez.

Zemin birlesik uydu fotografi (olculen kayma geri alinmis), binalar Microsoft izlerinin yerinde (gorunusleri temsili), moloz YALNIZ bilinen gercek yikik binalarda (canli/gercek.py).
sim_carla/sahne.py'nin parcalari ice aktarilir; o dosya degismez.
"""
import functools
import hashlib
import json
import math
import os
import pickle
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor

import carla
import numpy as np

from canli import alan as A, gercek, yolagi
from sim_carla import sahne as SH

YAKIN = 250.0                                               # rotanin her yanindan bu kadar yuklenir (m)
CIZIM = 100000.0                                            # nesnelerin cizildigi en uzak mesafe (cm)
OLCEK, PIKSEL = 8.0, 512                                    # zemin levhasi: ~175 x 91 m
EX, EY, UST = 226.54 / 20 * OLCEK, 121.36 / 20 * OLCEK, 7.796 / 20 * OLCEK
GX, GY = 2 * EX - 6.0, 2 * EY - 6.0
YOL_ALTI = 0.09                                             # zemin yol yuzeyinin bu kadar altinda: kaldirimsiz yolda tir yerini asfaltin bittigi bu basamaktan duzeltir (6 cm ustu gorunur)


def dunya(c):
    """Yol agini CARLA'da kurar (yaklasik yarim dakika)."""
    c.set_timeout(400)
    w = c.generate_opendrive_world(yolagi.xodr_carla(), carla.OpendriveGenerationParameters(vertex_distance=2.0, max_road_length=500.0, wall_height=0.0, additional_width=0.0, smooth_junctions=True, enable_mesh_visibility=True))
    c.set_timeout(60)
    return w


def _toplu(c, K, n=250):
    """sim_carla/sahne._toplu gibi, ama dunyayi ILERLETMEZ (o surum her toplu komutta bir adim attirir)."""
    ids = []
    for i in range(0, len(K), n):
        ids += [(r.actor_id if not r.error else 0) for r in c.apply_batch_sync(K[i:i + n], False)]
    return ids


# ---------------------------------------------------------------- binalar
def _bina_parca(L):
    """Bina izleri -> [(model no, olcek, x, y, aci)]  (sim_carla/sahne.bina_plani'nin tek bina adimi; iz listesi ve harita bizim)"""
    from shapely import STRtree
    from shapely.affinity import rotate, translate
    from shapely.geometry import Polygon, box
    h, out = yolagi.harita(), []
    Yk = [p.buffer(0) for p in gercek.yikik()] + [Polygon(e).buffer(0) for e in _enkaz()]
    T = STRtree(Yk)
    for no, kose in L:
        p, r = Polygon(kose).buffer(0), np.random.default_rng([11, no])
        if p.area < 30 or p.is_empty or any(Yk[i].intersects(p) for i in T.query(p)):
            continue
        q = p.minimum_rotated_rectangle
        c = np.array(q.exterior.coords)
        k = np.hypot(*np.diff(c[:3], axis=0).T)
        a = math.atan2(*(c[1] - c[0])[::-1]) if k[0] >= k[1] else math.atan2(*(c[2] - c[1])[::-1])
        U, W, x, y = max(k), min(k), q.centroid.x, q.centroid.y
        _, gx, gy = h.disari(np.array([x, y]), True)
        g = np.array([float(gx), float(gy)]) / max(math.hypot(float(gx), float(gy)), 1e-6)      # yoldan uzaklasan yon
        for kis, it in ((1.0, 0), (1.0, 1.5), (0.85, 0), (0.85, 2), (0.7, 1), (0.7, 3), (0.55, 2), (0.55, 4)):      # yola degiyorsa kucult ya da en cok 4 m geri it
            z = np.array(translate(rotate(box(-U * kis / 2, -W * kis / 2, U * kis / 2, W * kis / 2).segmentize(1.0), a, (0, 0), use_radians=True), *(np.array([x, y]) + it * g)).exterior.coords)
            if h.disari(z).min() > 1.0:
                break
        else:
            continue
        x, y = float(x + it * g[0]), float(y + it * g[1])
        U, W, t = U * kis, W * kis, 3.1 * int(r.integers(2, 7))
        if W < 4.0:
            continue
        aday = []
        for m, (_, ax, by, hz, _, _) in enumerate(SH.MODEL):
            for d in (0, 1):
                u, v = (ax, by) if d == 0 else (by, ax)
                n = max(1, int(round(U / (u * W / v))))
                s = min(W / v, U / (n * u))
                if 0.35 < s < 2.2:
                    aday.append((2 * (1 - n * u * v * s * s / (U * W)) + abs(math.log(hz * s / t)), m, d, n, s))
        if not aday:
            continue
        aday.sort()
        _, m, d, n, s = aday[int(r.integers(min(3, len(aday))))]
        u = SH.MODEL[m][1] if d == 0 else SH.MODEL[m][2]
        for j in range(n):
            e = (j - (n - 1) / 2) * u * s
            out.append((m, float(s), float(x + e * math.cos(a)), float(y + e * math.sin(a)), float(a + d * math.pi / 2)))
    return out


@functools.lru_cache(maxsize=1)
def _enkaz():
    return gercek.enkaz(yolagi.harita())


def bina_izleri():
    """Microsoft bina izleri (yerel eksen). [(no, koseler)]"""
    L = []
    for i, f in enumerate(json.load(open(A.BINA, encoding="utf-8"))["features"]):
        g = f["geometry"]
        for h in ([g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]):
            x, y = A.cevir("EPSG:4326", A.IZDUSUM).transform(*np.array(h[0])[:, :2].T)
            if max(abs(x).max(), abs(y).max()) < A.BOY / 2 + 60:
                L.append((i, np.c_[x, y]))
    return L


def bina_plani():
    """Butun alanin bina yerlesimi; bir kez hesaplanir."""
    oz = hashlib.sha1((yolagi.xodr_yap()[:200000] + str(os.path.getsize(A.BINA)) + str(os.path.getmtime(gercek.DOSYA)) + "v3").encode()).hexdigest()
    yol = os.path.join(A.VERI, "harita", "bina_plani.pkl")
    if os.path.exists(yol):
        o, P = pickle.load(open(yol, "rb"))
        if o == oz:
            return P
    I = bina_izleri()
    yolagi.harita(); _enkaz()
    with ProcessPoolExecutor(8) as ex:
        P = sum(ex.map(_bina_parca, [I[i::64] for i in range(64)]), [])
    pickle.dump((oz, P), open(yol, "wb"))
    return P


# ---------------------------------------------------------------- moloz (sim_carla/sahne.moloz ile ayni dizilis, komut yerine parca listesi)
def moloz_plani():
    """-> [(mesh yolu, olcek, x, y, z, aci, yat, dev)]"""
    from shapely import contains_xy, points
    from shapely.geometry import Polygon
    h, r, K = yolagi.harita(), np.random.default_rng(5), []
    f = lambda a, b: float(r.uniform(a, b))
    for e in _enkaz():
        p = Polygon(e)
        x0, y0, x1, y1 = p.bounds
        X, Y = np.meshgrid(np.arange(x0, x1, 1.0), np.arange(y0, y1, 1.0))
        q = np.c_[X.ravel(), Y.ravel()] + r.uniform(-0.15, 0.15, (X.size, 2))
        ic = p.buffer(-0.62)
        q = q[contains_xy(ic, q[:, 0], q[:, 1])] if len(q) else q
        if not len(q):
            continue
        kenar = ic.boundary.distance(points(q))
        for z in q[(h.disari(q) < 1.5) & (kenar < 1.6)]:
            K.append((SH.KUP, f(0.8, 1.0), float(z[0]), float(z[1]), 0.42, f(0, 1.5), f(-12, 12), 0.0))
    for p in gercek.yikik():
        ic, (x0, y0, x1, y1) = p.buffer(-1.0), p.bounds
        for x in np.arange(x0, x1, 5.0):
            for y in np.arange(y0, y1, 5.0):
                if contains_xy(ic, x, y) and h.disari(np.array([x, y])) > 4.5:
                    if r.random() < 0.65:
                        K.append((SH.DOSEME, f(0.18, 0.32), float(x), float(y), f(0.2, 2.4), f(0, 3.1), f(-24, 24), f(-24, 24)))
                    K.append((SH.KUP, f(1.2, 2.6), float(x + f(-2, 2)), float(y + f(-2, 2)), f(0.1, 0.9), f(0, 1.5), f(-30, 30), f(-30, 30)))
    return K


@functools.lru_cache(maxsize=1)
def moloz_izleri():
    """Gercek yikiklarin yola yakin moloz kuplerinin taban izleri (hakem icin). -> [(N,2)]"""
    from shapely.affinity import rotate, translate
    from shapely.geometry import box
    from shapely.ops import unary_union
    h, L = yolagi.harita(), []
    for yol, b, x, y, z, a, yat, dev in moloz_plani():
        if yol == SH.KUP and h.disari(np.array([x, y])) < 3.0:
            L.append(translate(rotate(box(-b / 2, -b / 2, b / 2, b / 2), a, (0, 0), use_radians=True), x, y))
    U = unary_union(L)
    return [np.array(g.exterior.coords)[:-1] for g in getattr(U, "geoms", [U])]


def yigin_plani(poligon, tohum):
    """Koydugumuz enkaz: poligonu dolduran moloz kupleri. -> (parca listesi, taban izleri)

    sim_carla/sahne.yigin gibi, ama kupler sinirin tam icine kadar dizilir ve hakem kuplerin GERCEK taban izine bakar (poligon cercevesine degil:
    lidar cerceveyi goremez, orada degme sayilirsa tir hic dokunmadigi seye carpmis olur)."""
    from shapely import contains_xy
    from shapely.affinity import rotate, translate
    from shapely.geometry import Polygon, box
    p, r, K, T = Polygon(poligon).buffer(0), np.random.default_rng([8, tohum]), [], []
    x0, y0, x1, y1 = p.bounds
    f = lambda a, b: float(r.uniform(a, b))
    for boy, ara in ((1.05, 0.95), (0.6, 0.6), (0.4, 0.4)):
        for x in np.arange(x0, x1, ara):
            for y in np.arange(y0, y1, ara):
                q, b, a = np.array([x, y]) + r.uniform(-0.1, 0.1, 2), boy * f(0.75, 1.0), f(0, 1.5)
                if not contains_xy(p, *q):
                    continue
                iz = translate(rotate(box(-b / 2, -b / 2, b / 2, b / 2), a, (0, 0), use_radians=True), *q)
                if not p.contains(iz):
                    continue
                K.append((SH.KUP, b, float(q[0]), float(q[1]), b * f(0.35, 0.5) + (0.35 if boy < 1 and r.random() < 0.4 else 0.0), a, 0.0, 0.0))
                T.append(iz)
    return K, T


# ---------------------------------------------------------------- zemin dokusu
class Foto:
    def __init__(self):
        import rasterio
        with rasterio.open(A.goruntu(A.SONRA)) as s:
            self.im, self.t = np.moveaxis(s.read([1, 2, 3]), 0, -1), s.transform
        self.dy, self.dx = json.load(open(A.KAYMA))[A.SONRA[1]][:2]

    def renk(self, X, Y):
        ux, uy = A.cevir(A.IZDUSUM, A.UTM).transform(np.asarray(X).ravel(), np.asarray(Y).ravel())
        q = ((np.asarray(ux) + self.dx - self.t.c) / self.t.a).astype(int)
        s = ((np.asarray(uy) - self.dy - self.t.f) / self.t.e).astype(int)
        ic = (q >= 0) & (q < self.im.shape[1]) & (s >= 0) & (s < self.im.shape[0])
        C = np.full((len(q), 3), (120, 112, 98), np.uint8)
        C[ic] = self.im[s[ic], q[ic]]
        return C.reshape(*np.asarray(X).shape, 3)

    def levha(self, a, b):
        """(a, b) numarali levhanin dokusu (n, n, 3)."""
        x, y, n = a * GX, b * GY, PIKSEL
        U, V = np.meshgrid((np.arange(n) + 0.5) / n, (np.arange(n) + 0.5) / n)
        X, Y = x + (0.49917 - V) / 0.0444 * OLCEK, y + (0.73537 - U) / 0.0444 * OLCEK      # doku eslemesi olculdu (KARARLAR.md 15)
        return (self.renk(X, Y) * 0.6).astype(np.uint8)


def ad_sirasi(adlar, once, n):
    """Az once konan n nesnenin adi, KONMA sirasiyla. CARLA her yeni nesneye oncekinden kucuk bir numara verir (olculdu: ..419, ..415, ..411); tepeden fotografla da dogrulandi."""
    L = [z for z in adlar if z not in once]
    if len(L) != n:
        raise RuntimeError("zemin levhası sayısı tutmuyor: %d kondu, %d göründü" % (n, len(L)))
    return sorted(L, key=lambda z: -int(z.rsplit("_", 1)[1]))


class Sahne:
    """yukle(xy): rotanin cevresini tam yukler (tir dururken). bosalt(xy): YOLCULUK ARASINDA, yeni rotaya uzak parcalari kaldirir."""

    def __init__(self, c, w):
        self.c, self.w, self.bl = c, w, w.get_blueprint_library()
        self.foto, self.havuz, self.doku = Foto(), ThreadPoolExecutor(3), {}
        P = [(SH.OPT + SH.MODEL[m][0] + "." + SH.MODEL[m][0], s, x, y, -YOL_ALTI, a, 0.0, 0.0) for m, s, x, y, a in bina_plani()]
        self.nb = len(P)
        self.P = P + moloz_plani()
        self.xy = np.array([q[2:4] for q in self.P])
        self.var, self.lev = {}, {}                         # parca no -> aktor, levha -> aktor
        self.hiz, self.suruste = None, 0                    # hiz(): tirin hizi (yolculukta); suruste: tir HAREKET EDERKEN konan parca (0 olmali)
        _toplu(c, [SH._mesh(self.bl, "/Engine/BasicShapes/Plane.Plane", 0, 0, -0.45, 4200.0)])      # ufka kadar duz taban
        SH.hava(w)

    def _koy(self, K):
        if self.hiz is not None and abs(self.hiz()) > 0.1:
            self.suruste += len(K)
        return _toplu(self.c, K)

    def _komut(self, i):
        yol, s, x, y, z, a, yat, dev = self.P[i]
        return SH._mesh(self.bl, yol, x, y, z, s, a, yat, dev)

    # ---- rota cevresi ----
    @staticmethod
    def _cizgi(xy):
        """Rota cizgisi 5 m'de bir (uclar dahil)."""
        xy = np.asarray(xy, float)
        s = np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))]
        u = np.r_[np.arange(0, s[-1], 5.0), s[-1]]
        return np.c_[np.interp(u, s, xy[:, 0]), np.interp(u, s, xy[:, 1])]

    def cevre(self, xy):
        """-> rotaya YAKIN'dan yakin parca numaralari (yakindan uzaga) ve zemin levhalari"""
        from scipy.spatial import cKDTree
        T = self._cizgi(xy)
        d = cKDTree(T).query(self.xy)[0]
        P = np.nonzero(d < YAKIN)[0]
        L = []
        for a in range(int(math.floor((T[:, 0].min() - YAKIN) / GX)), int(math.ceil((T[:, 0].max() + YAKIN) / GX)) + 1):
            for b in range(int(math.floor((T[:, 1].min() - YAKIN) / GY)), int(math.ceil((T[:, 1].max() + YAKIN) / GY)) + 1):
                u = np.hypot(np.maximum(abs(a * GX - T[:, 0]) - GX / 2, 0), np.maximum(abs(b * GY - T[:, 1]) - GY / 2, 0)).min()
                if u < YAKIN and max(abs(a * GX), abs(b * GY)) < A.BOY / 2 + 120:
                    L.append((u, (a, b)))
        return P[np.argsort(d[P])].tolist(), [k for _, k in sorted(L)]

    def eksik(self, xy):
        P, L = self.cevre(xy)
        return [i for i in P if i not in self.var], [k for k in L if k not in self.lev]

    def _doku_yap(self, k):
        return SH._doku(self.foto.levha(*k))

    def on_hazirla(self, xy):
        """Zemin dokularini arka planda uretir (CARLA'ya dokunmaz): surus baslayinca yukleme kisalsin."""
        K = self.eksik(xy)[1]
        for k in [k for k in self.doku if k not in K]:
            self.doku.pop(k).cancel()
        for k in K:
            if k not in self.doku:
                self.doku[k] = self.havuz.submit(self._doku_yap, k)

    def yukle(self, xy, adim, bildir=lambda oran: None):
        """Rota cevresindeki eksik her seyi koyar. adim(): dunyayi BIR adim ilerleten islev; cagiran, tir sahnedeyse onu frende tutan ve surucunun saatini
        durduran adimi verir. Bu dosya dunyayi kendiliginden ILERLETMEZ. -> konan parca sayisi"""
        P, L = self.eksik(xy)
        self.on_hazirla(xy)
        n, top = 0, len(P) + 25 * len(L)                    # levha dokusuyla birlikte ~25 parca kadar surer
        bildir(0.0)
        if L:                                               # once butun levhalar tek seferde; adlari bir adim sonra gorunur. O arada baska nesne konmaz: doku yalniz onlara gider
            once = set(self.w.get_names_of_all_objects())
            self.lev.update(zip(L, self._koy([SH._mesh(self.bl, SH.ZEMIN, a * GX, b * GY, -YOL_ALTI - UST - 0.004 * ((a + b) % 2), OLCEK) for a, b in L])))
            adim()
            for k, z in zip([k for k in L if self.lev[k]], ad_sirasi(self.w.get_names_of_all_objects(), once, sum(1 for k in L if self.lev[k]))):
                f = self.doku.pop(k, None)
                self.w.apply_color_texture_to_object(z, carla.MaterialParameter.Diffuse, f.result() if f else self._doku_yap(k))
                n += 25
                bildir(n / top)
                if n % 50 == 0:
                    adim()
        for j in range(0, len(P), 100):
            Q = P[j:j + 100]
            for i, a in zip(Q, self._koy([self._komut(i) for i in Q])):
                self.var[i] = a
            adim()
            n += len(Q)
            bildir(n / top)
        if P or L:
            self._uzagi_ciz()
            adim()
        return len(P) + len(L)

    def _uzagi_ciz(self):
        """CARLA dusuk kalitede her nesneyi ~100 m'den uzakta cizmez: yuklu bina, tir yaklastikca BELIRIYORDU. Sinir 1 km'ye cekilir. Sonradan konan nesne eski siniri
        alir ve ayar ancak DEGISINCE uygulanir: her yuklemede baska deger verilir. (Birim santimetre; olculdu.)"""
        q = self.w.get_settings()
        q.max_culling_distance = CIZIM + (1.0 if q.max_culling_distance == CIZIM else 0.0)
        self.w.apply_settings(q)

    def bosalt(self, xy):
        """Yolculuk bittikten sonra, yeni rotanin cevresinde olmayanlari kaldirir."""
        P, L = (set(q) for q in self.cevre(xy))
        X = [self.var.pop(i) for i in list(self.var) if i not in P] + [self.lev.pop(k) for k in list(self.lev) if k not in L]
        X = [a for a in X if a]
        for j in range(0, len(X), 250):
            self.c.apply_batch_sync([carla.command.DestroyActor(a) for a in X[j:j + 250]], False)
        return len(X)

    def sayi(self):
        return {"bina": sum(1 for i, a in self.var.items() if a and i < self.nb), "moloz": sum(1 for i, a in self.var.items() if a and i >= self.nb), "levha": len(self.lev), "konamayan": sum(1 for a in [*self.var.values(), *self.lev.values()] if not a)}
