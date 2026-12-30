"""Goruntu ile bina haritasi arasindaki kayma. MODEL CALISMAZ; yontem dr/kayma.py ve scripts/kayma_olc.py ile ayni.

  python -m canli.kayma        -> veri/canli/kayma.json   {cekim: [guneye m, doguya m, once medyan, kalan medyan, guvenilir parca, parca]}
"""
import json
import sys
from concurrent.futures import ProcessPoolExecutor

import pyproj  # noqa: F401
import numpy as np

from canli import alan as A


def olc(ad, yol):
    from dr import bina_maske as B
    from dr import kayma as Y
    from scripts import son_olcum as S
    x, tr, _, crs = S.goruntu_oku(yol)
    h = B.harita_oku(A.BINA, crs)
    g, p = Y.olc(x, B.maske(h, tr, x.shape[:2]), tr.a)
    _, q = Y.olc(x, B.maske(S.kaydir(h, *g[:2]), tr, x.shape[:2]), tr.a)
    son, n = Y.medyan_uzaklik(q)
    return ad, [round(g[0], 2), round(g[1], 2), round(Y.medyan_uzaklik(p)[0], 2), round(son, 2), n, len(q)], [round(float(np.hypot(*t[:2])), 1) for t in q if t[3]]


def main():
    from canli.indir import goruntuler  # noqa: F401
    J = {}
    I = [(A.SONRA[1], A.goruntu(A.SONRA)), (A.ONCE[1], A.goruntu(A.ONCE)), ("eski1km", A.goruntu(A.SONRA_YEDEK, "eski1km"))]
    with ProcessPoolExecutor(3) as ex:
        for ad, v, k in ex.map(olc, *zip(*I)):
            J[ad] = v
            print(ad, "guneye %.2f doguya %.2f | once medyan %.2f kalan %.2f | guvenilir %d/%d | kalan %%90: %.1f m" % (*v, np.percentile(k, 90)), "TAMAM" if v[3] <= 3.0 else "> 3 m")
    json.dump(J, open(A.KAYMA, "w"), indent=1)


if __name__ == "__main__":
    sys.exit(main())
