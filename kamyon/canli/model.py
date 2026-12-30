"""Hasar modeli, CANLI: uydu goruntusunden kare kare olasilik, sonra bina basina ortalama.

Yontem scripts/son_olcum.py ile aynidir (1024 px kare, 128 px bindirme, ortusen yerde ortalama; bina + 3 m payin ortalama olasiligi).
Hazir isaret OKUNMAZ: tek girdi goruntu, bina yerleri (hasarsiz) ve model agirligidir. T = docs/model_esik.json (Islahiye'de secildi).
"""
import functools
import hashlib
import json
import os
import threading

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A

PAY_M, KARO, BINDIRME = 3.0, 1024, 128
ADIM = KARO - BINDIRME


@functools.lru_cache(maxsize=1)
def esik():
    return json.load(open(os.path.join(A.AFET, "docs", "model_esik.json")))["T"]


@functools.lru_cache(maxsize=1)
def yukle():
    """-> f(uint8 HxWx3) -> olasilik HxW. SHA256 tutmazsa acilmaz."""
    import torch
    from dr.temiz_model import yukle as y
    from scripts.teshis import olasilik
    s = hashlib.sha256(open(A.MODEL, "rb").read()).hexdigest()
    if s != A.MODEL_SHA:
        raise RuntimeError("model dosyasi beklenen degil: " + s)
    dev = "cuda" if torch.cuda.is_available() and os.environ.get("DEVICE") != "cpu" else "cpu"
    m = y(A.MODEL, dev)
    kilit = threading.Lock()

    def f(x):
        with kilit:
            return olasilik(m, x, dev)
    f(np.zeros((KARO, KARO, 3), np.uint8))                  # ilk cagri yavas: acilista yap
    return f


class Goruntu:
    """Bir goruntu + ona oturtulmus bina haritasi. Olasilik TUTMAZ; her Tarama sifirdan baslar."""

    def __init__(self, yol, kayma, binalar=A.BINA):
        from dr import bina_maske as B
        from dr.infer import tile_starts
        from scripts import son_olcum as S
        self.rgb, self.tr, self.kap, self.crs = S.goruntu_oku(yol)
        self.H, self.W = self.rgb.shape[:2]
        self.harita = B.harita_oku(binalar, self.crs)       # poligonlar harita yerinde (yol agi ile ayni)
        self.g = S.kaydir(self.harita, *kayma)              # goruntudeki yeri
        self.R, self.C = tile_starts(self.H, KARO, ADIM), tile_starts(self.W, KARO, ADIM)
        self.n = len(self.g)
        k = S.bina_kimlik(self.g, self.tr, (self.H, self.W), PAY_M)
        self.kimlik = k
        d = k.ravel()
        self.alan = np.bincount(d, minlength=self.n + 1)[1:]
        bos = np.bincount(d, weights=(~self.kap).ravel().astype(float), minlength=self.n + 1)[1:]
        from shapely.geometry import box
        x0, y1 = self.tr * (0, 0)
        x1, y0 = self.tr * (self.W, self.H)
        self.tam = (self.alan > 0) & (bos == 0) & self.g.geometry.buffer(PAY_M).within(box(x0, y0, x1, y1)).to_numpy()
        from scipy import ndimage
        self.dilim = ndimage.find_objects(k, max_label=self.n)   # bina -> satir/sutun dilimi
        self.kareler = [(i, j) for i in range(len(self.R)) for j in range(len(self.C))]
        self.kare_bina = kare_binalari(self)

    def kare_kutusu(self, i, j):
        """Karenin UTM kutusu (goruntu yeri)."""
        r, c = self.R[i], self.C[j]
        x0, y1 = self.tr * (c, r)
        x1, y0 = self.tr * (min(c + KARO, self.W), min(r + KARO, self.H))
        return x0, y0, x1, y1


def kare_binalari(G):
    """Kare -> (o kareyi bekleyen binalar). Bina, sinir kutusunu orten BUTUN kareleri bekler; hangi kare son biterse bitsin orada hesaplanir.
    (29 Aralik'a kadar yalniz karede pikseli olan binalara bakiliyordu: son kare binanin yalniz kutusuna degiyorsa bina hic hesaplanmiyordu.)"""
    out = {k: [] for k in G.kareler}
    for b, d in enumerate(G.dilim):
        if d is None or not G.tam[b]:
            continue
        r, c = d
        for i, q in enumerate(G.R):
            if q < r.stop and q + KARO > r.start:
                for j, s in enumerate(G.C):
                    if s < c.stop and s + KARO > c.start:
                        out[i, j].append(b)
    return out


class Tarama:
    """Tek bir A-B istegi icin tarama. Kare islendikce bina olasiliklari kesinlesir."""

    def __init__(self, G):
        self.G = G
        self.top = np.zeros((G.H, G.W), np.float32)
        self.say = np.zeros((G.H, G.W), np.uint8)
        self.yapilan = set()
        self.p = np.full(G.n, np.nan)                       # bina olasiligi; nan: henuz bilinmiyor
        self._ortus = {}

    def _komsular(self, dil):
        """Bir pikseli orten butun kareler: bina ancak bunlarin hepsi islenince kesinlesir (tam alan taramasiyla ayni sonuc)."""
        G, (r, c) = self.G, dil
        return {(i, j) for i, q in enumerate(G.R) if q < r.stop and q + KARO > r.start for j, s in enumerate(G.C) if s < c.stop and s + KARO > c.start}

    def isle(self, i, j, f):
        """Kareyi modelden gecirir. -> bu kareyle kesinlesen bina numaralari"""
        G = self.G
        if (i, j) in self.yapilan:
            return []
        k = np.s_[G.R[i]:G.R[i] + KARO, G.C[j]:G.C[j] + KARO]
        self.top[k] += f(np.ascontiguousarray(G.rgb[k]))
        self.say[k] += 1
        self.yapilan.add((i, j))
        yeni = []
        for b in G.kare_bina[i, j]:
            if not np.isnan(self.p[b]):
                continue
            d = G.dilim[b]
            if b not in self._ortus:
                self._ortus[b] = self._komsular(d)
            if self._ortus[b] <= self.yapilan:
                m = G.kimlik[d] == b + 1
                self.p[b] = float((self.top[d][m] / self.say[d][m]).astype(float).mean())
                yeni.append(b)
        return yeni

    def bilinen(self):
        """Olasiligi KESIN olan alan: icindeki her pikseli orten butun kareler islenmis yer (UTM poligonu, harita yerinde degil goruntu yerinde)."""
        from shapely.geometry import box
        from shapely.ops import unary_union
        G = self.G
        eksik = [box(*G.kare_kutusu(i, j)) for i, j in G.kareler if (i, j) not in self.yapilan]
        x0, y1 = G.tr * (0, 0)
        x1, y0 = G.tr * (G.W, G.H)
        tum = box(x0, y0, x1, y1)
        return tum.difference(unary_union(eksik)) if eksik else tum
