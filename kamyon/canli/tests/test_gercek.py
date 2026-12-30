"""Engeller: tohumla tekrarlanir, yasak tohum reddedilir (gercek serit haritasi gerekir)."""
import os

import numpy as np
import pytest

from canli import gercek, yolagi

if not (os.path.exists(yolagi.XODR) and os.path.exists(gercek.DOSYA)):
    pytest.skip("harita ya da gercek liste yok", allow_module_level=True)


@pytest.fixture(scope="module")
def rota():
    h = yolagi.harita()
    p = max((q for q in h.parcalar if not q.kavsak), key=lambda q: q.uz)
    return h, p.xy


def test_tohum_ayni_engeli_verir(rota):
    h, xy = rota
    a, b = gercek.rastgele(h, xy, "tir", 7), gercek.rastgele(h, xy, "tir", 7)
    assert a == b and 1 <= len(a) <= 4 and all(q["tur"] in gercek.TUR for q in a)
    assert any(gercek.rastgele(h, xy, "tir", t) != a for t in (8, 9, 10))


def test_yasak_tohum(rota):
    with pytest.raises(ValueError):
        gercek.rastgele(*rota, "tir", 70005)


def test_elle_engel_yolda(rota):
    h, xy = rota
    x, y = xy[len(xy) // 2]
    d = gercek.elle(h, x + 3, y, "kapali", "tir")
    c = np.array(d["poligon"]).mean(0)
    assert h.disari(c) < 0 and np.hypot(*(c - (x, y))) < 12
    with pytest.raises(ValueError):
        gercek.elle(h, x, y, "bomba", "tir")


def test_gercek_yikik_bilinen_yerde():
    Y = gercek.yikik()
    assert len(Y) > 60 and sum(gercek.bilinen_alan().contains(p.centroid) for p in Y) > 60
