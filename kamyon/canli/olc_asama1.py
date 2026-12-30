"""Asama 1 olcutleri (OLCUTLER6.md).

  canli/py -m canli.olc_asama1 sure        (i)  calisan sunucuya sayfanin yaptigi istekler: rastgele iki tik -> rota
  canli/py -m canli.olc_asama1 once        (ii) 2022-07-26 ve 2023-02-11 goruntulerinde, ikisinde de tamami gorunen ayni binalarda isaret sayisi
Kural (olcumden once yazildi): tiklar alanin icinde duzgun dagilimli; 20 ROTALI cift toplanana kadar surer, "rota yok" cikanlar ayrica sayilir. -> sonuclar/tur6/asama1_*.csv
"""
import csv
import json
import os
import sys
import time

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A

KLASOR = os.path.join(A.KOK, "sonuclar", "tur6")


def sure(adres="http://127.0.0.1:8780", n=20, tohum=600):
    import requests
    r, L = np.random.default_rng(tohum), []
    w, s, e, k = A.kutu_derece(-40.0)
    while sum(q["sonuc"] == "rota" for q in L) < n and len(L) < 80:
        a, b = ([float(r.uniform(s, k)), float(r.uniform(w, e))] for _ in range(2))
        t = time.time()
        i = requests.post(adres + "/api/rota", json={"arac": "tir", "a": a, "b": b, "ayni": False}, timeout=30).json()["kimlik"]
        son, q = 0, None
        while q is None and time.time() - t < 120:
            d = requests.get(adres + "/api/olay", params={"is": i, "son": son}, timeout=30).json()
            for o in d["olay"]:
                son = o["no"] + 1
                if o["tur"] in ("rota", "rota_yok", "hata"):
                    q = o
            if not d["olay"]:
                time.sleep(0.05)
        L.append({"no": len(L) + 1, "a": "%.6f %.6f" % tuple(a), "b": "%.6f %.6f" % tuple(b), "sonuc": q["tur"] if q else "sure doldu", "tik_rota_sn": round(time.time() - t, 2), "uzunluk_m": q.get("uzunluk") if q else None, "taranan_kare": q.get("taranan") if q else None,
                  "gecis": q.get("gecis") if q else None, "manevra": q.get("manevra") if q else None, "not": (q or {}).get("metin", "")})
        print(L[-1], flush=True)
    os.makedirs(KLASOR, exist_ok=True)
    with open(os.path.join(KLASOR, "asama1_sure.csv"), "w", newline="", encoding="utf-8") as f:
        y = csv.DictWriter(f, L[0])
        y.writeheader()
        y.writerows(L)
    R = [q for q in L if q["sonuc"] == "rota"]
    print("ROTALI %d | 60 sn icinde %d | en uzun %.1f sn, ortanca %.1f sn | rota yok %d | hata/sure %d" % (len(R), sum(q["tik_rota_sn"] <= 60 for q in R), max(q["tik_rota_sn"] for q in R), np.median([q["tik_rota_sn"] for q in R]), sum(q["sonuc"] == "rota_yok" for q in L), sum(q["sonuc"] not in ("rota", "rota_yok") for q in L)))


def once():
    from canli import model as M
    kay, f, P = json.load(open(A.KAYMA)), M.yukle(), []
    for c in (A.ONCE, A.SONRA):
        G = M.Goruntu(A.goruntu(c), kay[c[1]][:2])
        T = M.Tarama(G)
        for i, j in G.kareler:
            T.isle(i, j, f)
        P.append((T.p, G.tam))
    o = P[0][1] & P[1][1]
    R = [{"goruntu": "%s %s" % c, "ortak_bina": int(o.sum()), "isaret": int((p[o] >= 0.5).sum()), "kapat": int((p[o] >= M.esik()).sum())} for c, (p, _) in zip((A.ONCE, A.SONRA), P)]
    os.makedirs(KLASOR, exist_ok=True)
    with open(os.path.join(KLASOR, "asama1_once_sonra.csv"), "w", newline="", encoding="utf-8") as g:
        y = csv.DictWriter(g, R[0])
        y.writeheader()
        y.writerows(R)
    print(R, "oran %.3f" % (R[0]["isaret"] / R[1]["isaret"]), "TUTTU" if R[0]["isaret"] <= 0.5 * R[1]["isaret"] else "TUTMADI")


if __name__ == "__main__":
    {"sure": sure, "once": once}[sys.argv[1]]()
