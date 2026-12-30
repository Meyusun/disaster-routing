"""CARLA'da rastgele yolculuklar: tarama -> rota -> cevre yukleme -> rastgele engeller -> T5 surusu. Sayfanin kullandigi kodun aynisi, kamera acik.

  canli/py -m canli.sinav 0 4                                  gelistirme (tohum 0-99) -> logs/canli7/surus.csv
  canli/py -m canli.sinav 91000 20 --sinav --arac tir          SON SINAV, BIR KEZ -> sonuclar/tur7/surus_tir.csv
  canli/py -m canli.sinav 92000 20 --sinav --arac kucuk        SON SINAV, BIR KEZ -> sonuclar/tur7/surus_kucuk.csv
Kural (sinavdan once yazildi): A ve B, aracin girebildigi yollarda rastgele; kus ucusu 300-1000 m, cizilen rota en cok 1500 m (surus 10 dakikada bitiyor; tir bu dar
sokaklarda manevralarla ortalama 3-4 m/sn gidiyor). Rota yoksa, uzunsa ya da A enkazin icindeyse "rota yok" / "rota uzun" / "A enkazda" diye yazilir ve ayni
tohumla yeni cift cekilir; 20 yolculuk bunlar disinda sayilir. Engeller: rastgele 2-4, ayni tohum.
"""
import argparse
import csv
import json
import math
import os
import subprocess
import sys
import time

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A

ROTA_EN_COK = 1500.0
SINAV = {"tir": 91000, "kucuk": 92000}                      # OLCUTLER7.md
ALAN = ["arac", "tohum", "deneme", "sonuc", "vardi", "carpti", "sure_sn", "yol_m", "rota_m", "rota_manevra", "yapilan_manevra", "ilk_ayni", "rota_degisimi", "rota_neden", "a_kayma_m", "a_deneme", "kare_bosluk_sn", "kare_bosluk_an", "kare_say", "kamera_yeniden", "suruste_konan", "yuklenen", "yukleme_sn", "yol_yukleme", "yol_yukleme_sn", "durakta_kayma_m", "plan_sn", "plan_en_uzun_sn", "gpu_mb", "bitis", "neden", "engeller", "bildirim_sayisi", "insan_en_yakin_m", "insan_en_yakin_an", "en_yakin_m", "en_cok_tasma_m", "sapma_p95_m", "konum_yan_p95_m", "kalan_kus_m", "kacirdigi", "yanlis", "dogru", "tik_rota_sn", "carpanlar", "kare_sn", "dusunme_sn", "dusunme_en_uzun_sn", "kod", "A", "B", "olaylar"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("ilk", type=int)
    ap.add_argument("adet", type=int)
    ap.add_argument("--sinav", action="store_true")
    ap.add_argument("--arac", default="tir")
    ap.add_argument("--kip", default="rastgele")
    ap.add_argument("--acik", action="store_true", help="bitince CARLA acik kalsin (gelistirme)")
    ap.add_argument("--dosya", default="surus", help="gelistirme kaydinin adi (logs/canli7/)")
    ap.add_argument("--karesiz", action="store_true", help="kamera kapali (gelistirme)")
    a = ap.parse_args()
    T = range(a.ilk, a.ilk + a.adet)
    if any(70000 <= t <= 79999 or 90000 <= t <= 90019 for t in T):
        sys.exit("bu tohumlar yasak (OLCUTLER7.md)")
    if a.sinav and (a.ilk, a.adet) != (SINAV[a.arac], 20) or not a.sinav and a.ilk + a.adet > 100:
        sys.exit("--sinav: tir 91000 20, kucuk 92000 20; gelistirme yalniz 0-99")
    yol = os.path.join(A.KOK, "sonuclar", "tur7", "surus_%s.csv" % a.arac) if a.sinav else os.path.join(A.KOK, "logs", "canli7", a.dosya + ".csv")
    kod = subprocess.run(["git", "describe", "--always", "--dirty", "--exclude=*"], cwd=A.KOK, capture_output=True, text=True).stdout.strip()
    bitti = set()
    if os.path.exists(yol):
        bitti = {int(r["tohum"]) for r in csv.DictReader(open(yol, encoding="utf-8")) if r["sonuc"] == "surus"}
    if a.sinav and bitti and set(T) <= bitti:
        sys.exit("Sınav zaten yapılmış: %s" % yol)
    import faulthandler
    import signal
    from canli import model as M, rota as R
    from canli.surus import Surus
    faulthandler.register(signal.SIGUSR1)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit("durduruldu"))      # CARLA da kapansin
    G = M.Goruntu(A.goruntu(A.SONRA), json.load(open(A.KAYMA))[A.SONRA[1]][:2])
    ag, f = R.Ag(G), M.yukle()
    son = [0.0]

    def yolla(d):
        if d["t"] == "olay":
            print("   ", d["sn"], d["metin"], flush=True)
        elif d["t"] == "asama":
            son[0] = 0.0
            print("      ", d["metin"], flush=True)
        elif d["t"] == "durum" and d["sn"] - son[0] >= 20:
            son[0] = d["sn"]
            print("       t %.0f  %.0f km/sa  kalan %s  %s" % (d["sn"], d["hiz"], d["kalan"], d["kisa"]), flush=True)
        elif d["t"] == "yukleme" and d["yuzde"] in (0, 100):
            print("       %s: %%%d" % (d["metin"], d["yuzde"]), flush=True)
        elif d["t"] in ("yeni_rota", "a_kaydi"):
            print("    ROTA", {k: v for k, v in d.items() if k not in ("rota", "t", "A")}, flush=True)
    s = Surus(yolla, canli=not a.karesiz, gercek_zaman=False)
    ok, bas, yasak, imk, _ = ag.girilir(a.arac)
    I, J = np.nonzero(bas)[0], np.nonzero(ok)[0]
    os.makedirs(os.path.dirname(yol), exist_ok=True)

    def yaz(r):
        yeni = not os.path.exists(yol)
        with open(yol, "a", newline="", encoding="utf-8") as g:
            y = csv.DictWriter(g, ALAN, extrasaction="ignore")
            if yeni:
                y.writeheader()
            y.writerow(r)
        print({k: r.get(k) for k in ALAN[:30]}, flush=True)
    try:
        for t in T:
            if t in bitti:
                continue
            r = np.random.default_rng([60, t])
            for den in range(1, 60):
                while True:
                    i, j = int(r.choice(I)), int(r.choice(J))
                    if 300 <= math.dist(ag.h.N[i], ag.h.N[j]) <= 1000:
                        break
                p, q = (R.derece([ag.h.N[k]])[0] for k in (i, j))
                z = R.Istek(ag, f, a.arac, p, q)
                z.start()
                z.tamam.wait()
                w = {"tohum": t, "deneme": den, "kod": kod, "arac": a.arac, "A": "%.6f %.6f" % tuple(p), "B": "%.6f %.6f" % tuple(q)}
                if not z.sonuc:
                    yaz({**w, "sonuc": "hata" if z.hata else "rota yok", "neden": z.hata or [o["metin"] for o in z.olay if o["tur"] == "rota_yok"][-1]})
                    continue
                if z.sonuc["uz"] > ROTA_EN_COK:
                    yaz({**w, "sonuc": "rota uzun", "rota_m": round(z.sonuc["uz"])})
                    continue
                w.update(rota_m=round(z.sonuc["uz"]), rota_manevra=z.sonuc["manevra"], tik_rota_sn=z.sonuc["sn"])
                s.rota, s.arac_kod = z.sonuc["xy"], a.arac
                s.engel_kur(a.kip, t)
                kk = [e[:3] for k, y in enumerate(ag.yollar) if z.hasar.kapali[k] for e in y["kenarlar"]]
                d = {"A": z.sonuc["A"], "B": z.sonuc["B"], "arac": a.arac, "kapali": z.sonuc["kapali"], "ceza": z.sonuc["ceza"], "yasak": yasak, "imkansiz": imk, "kapali_kenar": kk, "parcalar": z.sonuc["parcalar"]}
                s.incele = None if a.sinav else []
                for dene in range(3):                       # sunucu cokerse yolculuk bastan (sonuc secilmez: cokmede sonuc yoktur)
                    try:
                        k = s.kos(d)
                        break
                    except RuntimeError as e:
                        print("SUNUCU HATASI", e, flush=True)
                        s.w = None
                        s.cs.kapat()
                        time.sleep(3)
                else:
                    sys.exit("CARLA uc kez cevap vermedi")
                if k["bitis"] == "baslayamadi":
                    yaz({**w, "sonuc": "A enkazda", "neden": k["neden"]})
                    continue
                m = k.pop("model", {})
                if not a.sinav:          # gelistirme: takildigi an, CARLA'siz incelemek icin
                    import pickle
                    b = s.beyin
                    pickle.dump({"d": d, "poz": b.konum.poz, "engel": b.algi.engel, "tum": b.algi.tum, "suphe": b.algi.suphe, "kapali": b.servis.kapali, "imkansiz": b.imkansiz, "zor_bag": b.zor_bag, "iz": b.iz, "kh": s.kh, "incele": s.incele, "engeller": s.engeller, "izler": s.iz, "yol": None if b.yol is None else b.yol.xy, "surucu_i": b.surucu.i, "olay": b.olay, "durum": b.durum}, open(os.path.join(A.KOK, "logs", "canli7", "takildi_%s_%d.pkl" % (a.arac, t)), "wb"))
                gpu = subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True).stdout.strip()
                yaz({**w, **k, **m, "gpu_mb": gpu, "sonuc": "surus", "engeller": " ".join(q["tur"] for q in s.engeller)})
                break
    finally:
        if not a.acik:
            s.cs.kapat()
    print("KOSU BITTI", flush=True)


if __name__ == "__main__":
    main()
