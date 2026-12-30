"""Manevra cezasinin secimi: CARLA'siz, hafif benzetimde (sim_hafif), yalniz gelistirme tohumlari 0-99.

  canli/py -m canli.ceza_sec tarama.pkl 80,200,400 0 40 tir     -> logs/canli7/ceza_<arac>.csv
Her ceza ayni A-B ciftlerinde kosar. Surucu canli.surucu.CanliBeyin (T5); engel olarak 3B dunyadaki bina izleri, bilinen moloz ve sinavdaki rastgele enkazlar verilir.
Yuruyen insan yok (yalniz bekletir). Gercek CARLA degildir: secim icindir, sonuc diye kullanilmaz.
"""
import csv
import functools
import math
import os
import pickle
import sys
import time
from multiprocessing import get_context

import numpy as np

from canli import alan as A

ALAN = ["arac", "ceza", "tohum", "vardi", "carpti", "sure_sn", "yol_m", "rota_m", "rota_manevra", "yapilan_manevra", "bitis", "ayni", "hesap_sn"]


@functools.lru_cache(maxsize=1)
def _cisim():
    """3B dunyadaki binalarin (temsili modellerin) taban izleri + moloz. -> [(4,2)...], merkezler"""
    from canli import sahne as SA
    from sim_carla import sahne as SH
    L = []
    for m, s, x, y, a in SA.bina_plani():
        u, v = SH.MODEL[m][1] * s / 2, SH.MODEL[m][2] * s / 2
        c, d = math.cos(a), math.sin(a)
        L.append(np.array([(u, v), (-u, v), (-u, -v), (u, -v)]) @ np.array([[c, d], [-d, c]]) + (x, y))
    L += [np.asarray(q, float) for q in SA.moloz_izleri()]
    return L, np.array([q.mean(0) for q in L])


def kos_bir(a):
    from araclar.konum_hatasi import yap
    from araclar.kosu import kos
    from beyin.ayar import T5
    from canli import erisim, gercek, sahne as SA, surucu as SU, yolagi
    from canli.hizli_rota import AracRota
    from sim_hafif.sim import HafifSim
    dosya, ad, ceza, t = a
    t0 = time.time()
    D = _veri(dosya)
    h, C, arac = yolagi.harita(), D["arac"][ad], erisim.arac(ad)
    _, A_, B_ = next(q for q in C["cift"] if q[0] == t)
    w = {"arac": ad, "ceza": ceza, "tohum": t}

    def surucu():
        s = AracRota(h, C["yasak"], C["imk"], ceza)
        s.kapali, s.ceza = {p: list(i) for p, i in D["kapali"].items()}, dict(D["ceza"])
        b = SU.CanliBeyin(h, arac, tuple(B_[0]), servis=s, ayar=T5)
        b.imkansiz = set(C["imk"])
        return b, s
    en = None
    for p in A_:                                            # sayfadaki rota_bul'un kisa hali
        b, s = surucu()
        r = b.ilk_plan(p)
        if r and (en is None or r[1][1]["uz"] < en[1]["uz"]):
            en = p, r[1][1]
    if en is None:
        return {**w, "vardi": 0, "bitis": "rota yok"}
    p, r = en
    b, s = surucu()
    b.istenen = set(r["parcalar"])
    xy, _ = s.cizgi(r)
    L, M = _cisim()
    from scipy.spatial import cKDTree
    yak = cKDTree(xy[::5]).query(M)[0] < 260
    E = [q for q, k in zip(L, yak) if k]
    E += [np.array(q["poligon"]) for q in gercek.rastgele(h, xy, ad, t, SA._enkaz()) if "poligon" in q]
    sim = HafifSim(arac, *p, engeller=E, tohum=t, kaldirim=h)
    k = kos(sim, b, hata=yap("sabit", 0.6, 1), sure_sinir=600.0)
    ilk = s.yollar(b.ilk_rota) if b.ilk_rota else None
    return {**w, **k, "rota_m": round(float(np.hypot(*np.diff(xy, axis=0).T).sum())), "rota_manevra": s.manevra_say(r), "yapilan_manevra": sum(o["olay"] == "manevra" for o in b.olay),
            "ayni": int(ilk == s.yollar(r)), "hesap_sn": round(time.time() - t0)}


@functools.lru_cache(maxsize=1)
def _veri(dosya):
    return pickle.load(open(dosya, "rb"))


def main():
    dosya, cezalar, ilk, adet, ad = sys.argv[1], [int(q) for q in sys.argv[2].split(",")], int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    if not 0 <= ilk <= ilk + adet <= 100:
        sys.exit("yalniz gelistirme tohumlari 0-99")
    yol = os.path.join(A.KOK, "logs", "canli7", "ceza_%s.csv" % ad)
    bitti = {(int(r["ceza"]), int(r["tohum"])) for r in csv.DictReader(open(yol))} if os.path.exists(yol) else set()
    from canli import yolagi
    yolagi.harita(); _cisim(); _veri(dosya)
    L = [(dosya, ad, c, t) for t in range(ilk, ilk + adet) for c in cezalar if (c, t) not in bitti]
    with get_context("fork").Pool(int(os.environ.get("SUREC", 14))) as P:
        for r in P.imap_unordered(kos_bir, L):
            yeni = not os.path.exists(yol)
            with open(yol, "a", newline="") as f:
                y = csv.DictWriter(f, ALAN, extrasaction="ignore")
                if yeni:
                    y.writeheader()
                y.writerow(r)
            print({k: r.get(k) for k in ALAN}, flush=True)


if __name__ == "__main__":
    main()
