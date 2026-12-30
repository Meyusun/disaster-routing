"""sim_carla/sim.CarlaSim'in bu sahneye uyarlanmis hali (o dosya degismez): alcak engel on islemesi.

CarlaSim._alcak, burnun onune saglam bir duzlem oturtup ondan yuksek noktalari "alcak engel" adayi verir. Kaldirimsiz T kavsaginda yolun bittigi alcak zemin duzlemi
egiyor, duz asfalt 12-17 cm yuksek gorunuyor ve surucu bos yolu kapali bildiriyordu (gelistirme tohumlari 20 ve 30). Burada bir noktanin yuksekligi, duzlemden ve tirin
bastigi yol duzeyinden olculenlerin KUCUGUDUR. Gercek cisimler (enkaz, yatan insan ~30 cm) ikisinden de yuksektir ve aynen kalir.
Kucuk aracta tek lidar tavanin ortasindaydi ve tavan, burnun onundeki 15 m'den cogunu golgeliyordu: alcak engel algisi hic calismiyor, yatan insan gorulmuyordu
(gelistirme tohumu 30'da carpti). Buyuk kamyondaki yerlesim (KARARLAR.md, 19: biri onde biri arkada, 2 m yukseklikte iki lidar) burada iki araca da uygulanir.
Yol duzeyi (yol_dz): CarlaSim onu aracin on ve arkasindaki seritten olcer ve yavasca izler. Bu sahnede yol disi zemin yolun 9 cm altindadir; T kavsaginda disariya bakarak
bekleyen arac o zemini yol sanip duzeyi -8 cm'ye kaydiriyor, bos asfalti 12-16 cm'lik engel goruyordu (gelistirme tohumu 32). Burada yolun DUNYADAKI yuksekligi ilk 10 taramada
olculur ve sonra sabittir (sahne duz); arac alcalir ya da yatarsa (tekeri yoldan inerse 5-7 cm, tohum 66) yol_dz kadar duzeltilir, yol alcalmis sayilmaz.
Sinir: bu, sahnenin duz olmasina dayanir (OpenStreetMap'te yukseklik yok); yokuslu bir sahnede inise bakan cisim eksik gorulebilir.
"""
import math
import queue

import numpy as np

from sim_carla import sim as S
from sim_carla.sim import DT, CarlaSim


def yol_duzeyi(X, Y, z, A):
    """A: (N,3) [x, y, duzlemden yukseklik], (X, Y, z)'nin alt kumesi. -> yuksekligi min(duzlemden, yol duzeyinden) olan ve 4,5 cm'yi gecenler"""
    if not len(A):
        return A
    k = X + 1j * Y
    s = np.argsort(k)
    i = s[np.searchsorted(k[s], A[:, 0] + 1j * A[:, 1])]
    e = np.minimum(A[:, 2], z[i])
    m = e > 0.045
    return np.c_[A[m, :2], e[m]]


class CanliSim(CarlaSim):
    def __init__(self, w, x, y, aci, poligonlar=(), kamera=None, kamyon=S.KAMYON, lidar=True, **ek):
        self.yol_dunya = None
        super().__init__(w, x, y, aci, poligonlar, kamera, kamyon, lidar, **ek)
        if lidar and kamyon != S.BUYUK:
            self._iki_lidar()
            self.pay = (0.6, 0.2)                            # frende burun egilir: buyuk kamyondaki pay (0,15 m iken kendi burnunu engel saniyordu, gelistirme tohumlari 30 ve 36)

    def _iki_lidar(self):
        """Tavandaki tek lidarin yerine, sim_carla.sim'in buyuk kamyona koydugunun aynisi: onde 64, arkada 32 halka, 2 m yukseklikte."""
        import carla
        eski = self.lidar
        eski.stop()
        self.aktor.remove(eski)
        eski.destroy()
        bb, lb = self.v.bounding_box, self.w.get_blueprint_library().find("sensor.lidar.ray_cast")
        for k, d in dict(range=40, rotation_frequency=1 / DT, upper_fov=2, lower_fov=-32, horizontal_fov=360, dropoff_general_rate=0.0, dropoff_intensity_limit=1.0, dropoff_zero_intensity=0.0, noise_stddev=0.03).items():
            lb.set_attribute(k, str(d))
        self.taramalar = []
        for x, halka in ((bb.location.x + bb.extent.x + 0.12, 64), (bb.location.x - bb.extent.x - 0.12, 32)):
            lb.set_attribute("channels", str(halka))
            lb.set_attribute("points_per_second", str(int(halka * 720 / DT)))
            self.lidar = self.w.spawn_actor(lb, carla.Transform(carla.Location(x, 0, 2.0)), attach_to=self.v)
            self.aktor.append(self.lidar)
            q = queue.Queue()
            self.taramalar.append(q)
            self.lidar.listen(q.put)
        self.tarama = self.taramalar[0]
        for _ in range(2):
            self.w.tick()
        self.t0 = self.w.get_snapshot().timestamp.elapsed_seconds
        self._bosalt()

    def _oku(self):
        if self.yol_dunya is not None:
            self.yol_dz = self.yol_dunya - self.zemin_z      # CarlaSim bunu taramada en cok 0,4 mm oynatir
        L = super()._oku()
        if self.yol_dunya is None and self.yol_dz is not None and self.yol_n >= 10:
            self.yol_dunya = self.yol_dz + self.zemin_z
        return L

    def _alcak(self, D, z):
        A = super()._alcak(D, z)
        dx, dy = D[:, 0] - self.x, -D[:, 1] - self.y
        c, s = math.cos(self.aci), math.sin(self.aci)
        return yol_duzeyi(dx * c + dy * s, -dx * s + dy * c, z, A)
