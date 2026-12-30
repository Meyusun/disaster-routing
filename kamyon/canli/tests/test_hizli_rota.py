"""HizliRota, beyin.rota.RotaServisi ile ayni cevabi verir (gercek 3 km'lik ag, rastgele kapatma ve yasaklarla)."""
import os

import numpy as np
import pytest

from beyin.rota import RotaServisi
from canli import yolagi
from canli.hizli_rota import HizliRota

if not os.path.exists(yolagi.XODR):
    pytest.skip("harita yok", allow_module_level=True)


@pytest.mark.parametrize("tohum", range(6))
def test_ayni_cevap(tohum):
    h, r = yolagi.harita(), np.random.default_rng(tohum)
    n = len(h.parcalar)
    yasak = set(int(q) for q in r.choice(n, int(n * [0, .05, .15, .3, .1, .2][tohum]), replace=False))
    a, b = RotaServisi(h, None, yasak), HizliRota(h, None, yasak)
    for p in r.choice(n, 400, replace=False):
        k = [int(r.integers(len(h.parcalar[p].xy)))]
        a.kapali[int(p)], b.kapali[int(p)] = list(k), list(k)
    c = {int(p): float(r.uniform(1, 6)) for p in r.choice(n, 800, replace=False)}
    a.ceza, b.ceza = dict(c), dict(c)
    yol = 0
    for t in range(14):
        if t == 7:                                          # surus sirasinda yeni bir yol kapanir
            q = h.parcalar[int(r.integers(n))]
            for s in (a, b):
                s.noktayi_kapat(*q.xy[len(q.xy) // 2], float(q.aci[len(q.xy) // 2]))
        i, j = r.integers(len(h.N), size=2)
        bas, B = (int(h.Np[i]), int(h.Ni[i])), a.hedefler(*h.N[j], float(h.Naci[j]))
        x, y, z = a.rota(bas, B), b.rota(bas, B), b.rota(bas, B)
        assert (x is None) == (y is None) == (z is None)
        if x:
            yol += 1
            assert abs(x["uz"] - y["uz"]) < 1e-6 and x["son"] == y["son"] and x["parcalar"] == y["parcalar"] == z["parcalar"]
    assert yol or tohum in (2, 3, 5)


def test_gecici_yasak_onbellegi_bozmaz():
    h = yolagi.harita()
    s, r = HizliRota(h), np.random.default_rng(3)
    while True:
        i, j = r.integers(len(h.N), size=2)
        bas, B = (int(h.Np[i]), int(h.Ni[i])), s.hedefler(*h.N[j], float(h.Naci[j]))
        a = s.rota(bas, B)
        if a and len(a["parcalar"]) > 8:
            break
    p = a["parcalar"][4]
    s.yasak = s.yasak | {p}
    b = s.rota(bas, B)
    assert b is None or p not in b["parcalar"]
    s.yasak = s.yasak - {p}
    assert s.rota(bas, B)["parcalar"] == a["parcalar"]
