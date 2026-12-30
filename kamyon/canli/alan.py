"""Canli sistemin alani ve dosya yerleri. Buyuk dosyalar veri/canli/ altindadir (git disi).

Eksenler:
  derece   EPSG:4326 (sayfa)
  UTM      EPSG:32637 (uydu goruntusu, yol agi)
  yerel    enlemesine Mercator, sifir noktasi MERKEZ: x dogu, y kuzey, metre (serit haritasi ve CARLA; CARLA'da y ters)
"""
import functools
import os
import sys

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AFET = os.path.join(KOK, "veri", "afet-rota")
VERI = os.environ.get("CANLI_VERI") or os.path.join(KOK, "veri", "canli")
if AFET not in sys.path:
    sys.path.append(AFET)                                   # dr/ ve scripts/ (degistirilmez)

MERKEZ = (37.5800, 36.9328)                                 # enlem, boylam
BOY = 3000.0                                                # alanin kenari (m)
TARIH = "2023-02-05"                                        # OSM yollarinin tarihi
UTM = "EPSG:32637"
SONRA = ("2023-02-11", "10300100E291D100")
SONRA_YEDEK = ("2023-02-11", "10300100E19A4400")
ONCE = ("2022-07-26", "10300100D797E100")
MODEL = os.path.join(VERI, "model", "temiz_seed1.pth")
MODEL_SHA = "255619f0242daea5a5cf7399ab439a8fffa6075640993b6a2313808ce7fe3331"
BINA = os.path.join(VERI, "ms_binalar.geojson")
KAYMA = os.path.join(VERI, "kayma.json")                    # goruntu - bina haritasi kaymasi (modelsiz olculur)
IZDUSUM = "+proj=tmerc +lat_0=%s +lon_0=%s +k=1 +x_0=0 +y_0=0 +datum=WGS84 +units=m +no_defs" % MERKEZ


def goruntu(cekim, ad="alan"):
    return os.path.join(VERI, "uydu_%s_%s_%s.tif" % (ad, *cekim))


@functools.lru_cache(maxsize=None)
def cevir(a, b):
    from pyproj import Transformer
    return Transformer.from_crs(a, b, always_xy=True)


@functools.lru_cache(maxsize=1)
def kutu_utm():
    x, y = cevir("EPSG:4326", UTM).transform(MERKEZ[1], MERKEZ[0])
    return x - BOY / 2, y - BOY / 2, x + BOY / 2, y + BOY / 2


def kutu_derece(pay=0.0):
    """(bati, guney, dogu, kuzey)"""
    x0, y0, x1, y1 = kutu_utm()
    return cevir(UTM, "EPSG:4326").transform_bounds(x0 - pay, y0 - pay, x1 + pay, y1 + pay)
