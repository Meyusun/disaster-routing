"""CARLA'ya giden yol dosyasi: ayni ag, ama surus seridine tasan kaldirim yok; hafif uzaklik alanlari dogru."""
import os

import numpy as np
import pytest

from canli import yolagi

if not os.path.exists(yolagi.XODR):
    pytest.skip("harita yok", allow_module_level=True)


def _tasan(xodr):
    """Kaldirim seridinin, serit haritasinda yolun 30 cm'den cok icinde kaldigi waypoint sayisi."""
    import carla
    m, h, P = carla.Map("t", xodr), yolagi.harita(), []
    for bas, _ in m.get_topology():
        w = bas.get_right_lane()
        while w is not None and w.lane_type != carla.LaneType.Sidewalk and w.lane_id * bas.lane_id > 0:
            w = w.get_right_lane()
        if w is None or w.lane_type != carla.LaneType.Sidewalk:
            continue
        L = [w] + list(w.next_until_lane_end(2.0))
        P += [(q.transform.location.x, -q.transform.location.y) for q in L if q.lane_width > 0.5]
    return int((h.disari_alt(np.array(P)) < -0.3).sum()), len(P)


def test_seride_tasan_kaldirim_kalmadi():
    once, n = _tasan(yolagi.xodr_yap())
    sonra, m = _tasan(yolagi.xodr_carla())
    assert once > 500 and sonra < 0.05 * once
    assert m > 0.95 * n                                     # kaldirimlarin cogu yerinde: konum duzeltmesi ona dayaniyor


def test_yol_agi_ayni():
    import carla
    a, b = (carla.Map("t", x).get_topology() for x in (yolagi.xodr_yap(), yolagi.xodr_carla()))
    k = lambda T: {(p.road_id, p.lane_id, q.road_id, q.lane_id) for p, q in T if p.road_id != q.road_id}      # yol ici bolum gecisleri haric
    assert k(a) == k(b)


def test_hafif_alanin_egimi_np_gradient_ile_ayni():
    h = yolagi.harita()
    S = np.asarray(h.sdf[4000:4800, 4000:4800]).astype("float32")
    gy, gx = np.gradient(S, 0.25)
    i, j = np.random.default_rng(0).integers(1, 799, (2, 5000))
    assert np.abs(h.gx[i + 4000, j + 4000] - gx[i, j]).max() < 1e-6 and np.abs(h.gy[i + 4000, j + 4000] - gy[i, j]).max() < 1e-6
