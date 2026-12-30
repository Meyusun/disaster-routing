"""Asama 2 olcutu (iv): haritadaki nokta ile CARLA'daki nokta ayni yer mi?   canli/py -m canli.olc_hiza   (3B sehir acikken) -> sonuclar/tur6/hiza.csv

Rastgele 20 OSM yol noktasi (kavsaktan en az 15 m uzak; kavsakta yolun ortasi tanimsiz). Nokta enlem-boylamdan CARLA eksenine cevrilir. Iki olcu:
  yuzey_m  yola dik yonde yukaridan isin atilir, CARLA'daki yol yuzeyinin ORTASINA uzaklik (ilk olcu; bitisik ya da eklenmis seritte yaniltir)
  serit_m  OSM cizgisine karsilik gelen yere uzaklik: iki yonlu yolda iki yonun arasindaki cizgi, tek yonlu yolda en yakin serit merkezi
"""
import csv
import math
import os

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A, yolagi


def noktalar(n=20, tohum=61):
    """OSM yollarindan (dr grafi, ham OSM cizgisi) uzunlukla orantili rastgele noktalar. -> [(enlem, boylam, aci_yerel)]"""
    from beyin.haritalar import donusturucu
    from dr import yol_kapatma as K
    G, r, tur = yolagi.graf(), np.random.default_rng(tohum), set(donusturucu().YOLLAR)
    Y = [y for y in K.yollar(G) if y["cizgi"].length > 34 and set(np.atleast_1d(y["d"].get("highway")).tolist()) & tur]
    tek = {id(y["cizgi"]): y["d"].get("oneway") for y in Y}
    L, w = [], np.array([y["cizgi"].length for y in Y])
    while len(L) < n:
        c = Y[int(r.choice(len(Y), p=w / w.sum()))]["cizgi"]
        s = float(r.uniform(15, c.length - 15))
        p, a, b = (c.interpolate(s + d) for d in (0, -1, 1))
        x, y = A.cevir(A.UTM, A.IZDUSUM).transform([p.x, a.x, b.x], [p.y, a.y, b.y])
        if max(abs(x[0]), abs(y[0])) < A.BOY / 2 - 40:
            lo, la = A.cevir(A.UTM, "EPSG:4326").transform(p.x, p.y)
            L.append((la, lo, math.atan2(y[2] - y[1], x[2] - x[1]), bool(tek[id(c)])))
    return L


def main():
    import carla
    from sim_carla import sim as S
    w, R = S.baglan(int(os.environ.get("CANLI_CARLA_PORT", 2000)), 30.0).get_world(), []
    m = w.get_map()

    def serit(x, y, a, tek):
        """CARLA haritasindaki seritlerden OSM cizgisinin karsiligi. -> uzaklik"""
        u, n, en = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)]), {1: 99.0, -1: 99.0}
        for e in np.arange(-8, 8.01, 0.5):
            q = m.get_waypoint(carla.Location(float(x + e * n[0]), float(-(y + e * n[1])), 0.0), project_to_road=True)
            f = q.transform.get_forward_vector()
            c = np.array([q.transform.location.x - x, -q.transform.location.y - y])
            k = f.x * u[0] - f.y * u[1]
            if abs(k) > 0.9 and abs(c @ u) < 1.5:
                yon = 1 if k > 0 else -1
                en[yon] = min(en[yon], float(c @ n), key=abs)
        if not tek and max(abs(en[1]), abs(en[-1])) < 9:
            return abs(en[1] + en[-1]) / 2
        return min(abs(en[1]), abs(en[-1]))
    for la, lo, a, tek in noktalar():
        x, y = A.cevir("EPSG:4326", A.IZDUSUM).transform(lo, la)
        n, e = np.array([-math.sin(a), math.cos(a)]), np.arange(-14, 14.01, 0.1)
        z = []
        for q in e:
            p = w.ground_projection(carla.Location(float(x + q * n[0]), float(-(y + q * n[1])), 3.0), 4.0)
            z.append(p.location.z if p else -9.0)
        yol = np.abs(np.array(z)) < 0.05                    # yol yuzeyi 0 m; kaldirim +0,15, zemin -0,09
        i = np.nonzero(yol)[0]
        if not len(i):
            R.append({"enlem": la, "boylam": lo, "tek_yon": tek, "yol_eni_m": 0, "yuzey_m": 99.0, "serit_m": round(serit(x, y, a, tek), 2)})
            continue
        k = i[np.abs(e[i]).argmin()]
        s = t = k
        while s > 0 and yol[s - 1]:
            s -= 1
        while t < len(e) - 1 and yol[t + 1]:
            t += 1
        R.append({"enlem": round(la, 7), "boylam": round(lo, 7), "tek_yon": tek, "yol_eni_m": round(float(e[t] - e[s]), 1), "yuzey_m": round(abs(float(e[s] + e[t]) / 2), 2), "serit_m": round(serit(x, y, a, tek), 2)})
    os.makedirs(os.path.join(A.KOK, "sonuclar", "tur6"), exist_ok=True)
    with open(os.path.join(A.KOK, "sonuclar", "tur6", "hiza.csv"), "w", newline="", encoding="utf-8") as f:
        c = csv.DictWriter(f, R[0])
        c.writeheader()
        c.writerows(R)
    print(R)
    for ad in ("serit_m", "yuzey_m"):
        h = np.array([q[ad] for q in R])
        print("%s: medyan %.2f m, en buyuk %.2f m" % (ad, np.median(h), h.max()), "TUTTU" if np.median(h) <= 2 and h.max() <= 3 else "TUTMADI")


if __name__ == "__main__":
    main()
