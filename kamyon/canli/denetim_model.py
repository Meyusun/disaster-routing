"""Asama 0 c/d: model dogru kurulmus mu, ne kadar hizli?   python -m canli.denetim_model eski|tum|once

eski: eski 1 km'lik karede (10300100E19A4400) CANLI kosu, kayittaki 85 isaretle karsilastirma. Kayit YALNIZ burada okunur; rota tarafi bu dosyayi ice aktarmaz.
tum / once: butun alan, deprem sonrasi / oncesi goruntu: sure, bellek, isaret sayisi.
"""
import json
import os
import sys
import time

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A, model as M


def kos(yol, ad):
    import torch
    t = time.time()
    G = M.Goruntu(yol, json.load(open(A.KAYMA))[ad][:2])
    t1 = time.time()
    f = M.yukle()
    t2 = time.time()
    torch.cuda.reset_peak_memory_stats()
    T = M.Tarama(G)
    for i, j in G.kareler:
        T.isle(i, j, f)
    t3 = time.time()
    p = T.p
    r = {"kare": len(G.kareler), "gorunen_bina": int(G.tam.sum()), "kapat": int((p >= M.esik()).sum()), "belirsiz": int(((p >= 0.5) & (p < M.esik())).sum()),
         "hazirlik_sn": round(t1 - t, 1), "model_acilis_sn": round(t2 - t1, 1), "tarama_sn": round(t3 - t2, 1), "ekran_karti_en_cok_MB": round(torch.cuda.max_memory_reserved() / 1e6)}
    return G, T, r


def surum():
    import segmentation_models_pytorch as smp
    import timm
    import torch
    return "torch %s, smp %s, timm %s" % (torch.__version__, smp.__version__, timm.__version__)


def eski(yol=None):
    G, T, r = kos(yol or A.goruntu(A.SONRA_YEDEK, "eski1km"), "eski1km")
    from shapely.geometry import shape
    from shapely.ops import transform
    from shapely.strtree import STRtree
    K = json.load(open(os.path.join(A.AFET, "data", "model_isaret", "maras.geojson")))["features"]
    f = A.cevir("EPSG:4326", A.UTM).transform
    KP = [transform(f, shape(k["geometry"])) for k in K]
    ix = np.nonzero(T.p >= 0.5)[0]
    g = G.harita.geometry.to_numpy()
    agac, es, fark = STRtree(KP), {}, []
    for i in ix:
        for j in agac.query(g[i], predicate="intersects"):
            if g[i].intersection(KP[j]).area > 0.8 * max(g[i].area, KP[j].area):
                es[int(i)] = int(j)
    sev = lambda p: "kapat" if p >= M.esik() else "belirsiz"
    fark = [abs(T.p[i] - K[j]["properties"]["olasilik"]) for i, j in es.items()]
    r.update(kayit=len(K), kayit_kapat=sum(k["properties"]["seviye"] == "kapat" for k in K), ayni_bina=len(es), ayni_seviye=sum(sev(T.p[i]) == K[j]["properties"]["seviye"] for i, j in es.items()),
             yalniz_canli=len(ix) - len(es), yalniz_kayit=len(K) - len(set(es.values())), olasilik_farki_en_cok=round(float(max(fark, default=9)), 4))
    r["farkli_bina"] = r["yalniz_canli"] + r["yalniz_kayit"] + r["ayni_bina"] - r["ayni_seviye"]
    r["TUTTU"] = bool(r["farkli_bina"] <= 2)
    return r


if __name__ == "__main__":
    q = sys.argv[1]
    r = eski(sys.argv[2] if len(sys.argv) > 2 else None) if q == "eski" else kos(A.goruntu(A.SONRA if q == "tum" else A.ONCE), (A.SONRA if q == "tum" else A.ONCE)[1])[2]
    print(q, r, flush=True)
    r["surum"] = surum()
    r["goruntu"] = sys.argv[2] if len(sys.argv) > 2 else "indirilen"
    json.dump(r, open(os.path.join(A.KOK, "logs", "canli", "model_%s.json" % q), "w"), indent=1)
