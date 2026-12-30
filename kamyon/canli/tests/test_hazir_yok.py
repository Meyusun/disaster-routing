"""1. kural: hazir hasar bilgisi yok.

Asil kanit (b): yasak dosyalarin HIC OLMADIGI bir proje kopyasinda, ROTASI OLAN ayni istek ayni isaretleri, ayni kapali yollari ve ayni rotayi verir. Kod gercekten
kopyalanir (baglanti degil): dr/ ve scripts/ kendi yerini resolve() ile buldugu icin baglanti asil klasore donerdi.
Yardimci (a): Python'un actigi dosyalar izlenir. GDAL'in actiklarini gormez; bu yuzden tek basina kanit degildir.
"""
import json
import os
import shutil
import subprocess
import sys

import pytest

from canli import alan as A

YASAK = ("model_isaret/", "maras.geojson", "islahiye.geojson", "emsr", "gercek_yikik", "maras_yollar.json", "binalar.npz", "son_olcum/", "tum_isaret")
HAZIR = os.path.exists(A.goruntu(A.SONRA)) and os.path.exists(A.MODEL)

KOD = r'''
import json, sys
yasak, acilan = json.loads(sys.argv[1]), []
def izle(ad, a):
    if ad == "open" and isinstance(a[0], (str, bytes)):
        y = a[0].decode(errors="replace") if isinstance(a[0], bytes) else a[0]
        if any(q in y.lower().replace("\\", "/") for q in yasak):
            acilan.append(y)
sys.addaudithook(izle)
import numpy as np
from canli import alan as A, model as M, rota as R
G = M.Goruntu(A.goruntu(A.SONRA), json.load(open(A.KAYMA))[A.SONRA[1]][:2])
ag, f = R.Ag(G), M.yukle()
q = R.Istek(ag, f, "tir", (37.575189, 36.943743), (37.579313, 36.944450), tum=True)
q.start(); q.tamam.wait()
p = q.tarama.p
print("SONUC " + json.dumps({"kok": A.KOK, "yasak_acilan": acilan, "hata": q.hata, "kapat": int((p >= M.esik()).sum()), "belirsiz": int(((p >= 0.5) & (p < M.esik())).sum()), "uz": q.sonuc and round(q.sonuc["uz"], 2),
      "yollar": q.sonuc and q.sonuc["yollar"], "kapali": int(q.hasar.kapali.sum()), "kare": len(q.tarama.yapilan),
      "dosyalar": sorted({__import__("os").path.realpath(m.__file__) for n, m in sys.modules.items() if getattr(m, "__file__", None) and n.split(".")[0] in ("dr", "scripts", "canli", "beyin", "araclar")}), "moduller": sorted(m for m in sys.modules if m.startswith("canli."))}))
'''


def _baglar(kok, hedef):
    """Projenin yasak dosyalar OLMADAN kopyasi. Kod kopyalanir; yalniz veri/canli (goruntu, model, yol, bina yeri) baglantidir."""
    yoksay = shutil.ignore_patterns("__pycache__", "tests", "*.geojson", "*.log")
    for ad in ("beyin", "araclar", "hazir_kod", "sim_carla", "canli"):
        shutil.copytree(os.path.join(kok, ad), os.path.join(hedef, ad), ignore=yoksay)
    for ad in ("dr", "scripts", "docs"):
        shutil.copytree(os.path.join(kok, "veri", "afet-rota", ad), os.path.join(hedef, "veri", "afet-rota", ad), ignore=yoksay)
    os.symlink(os.path.join(kok, "veri", "canli"), os.path.join(hedef, "veri", "canli"))


def _calistir(kok):
    env = {**os.environ, "PYTHONPATH": kok, "PYTHONNOUSERSITE": "1", "LC_ALL": "C", "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.Popen([sys.executable, "-c", KOD, json.dumps(YASAK)], cwd=kok, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


@pytest.fixture(scope="module")
def ikisi(tmp_path_factory):
    if not HAZIR:
        pytest.skip("uydu goruntusu ya da model yok (python -m canli.indir)")
    k = str(tmp_path_factory.mktemp("yasaksiz"))
    _baglar(A.KOK, k)
    out = []
    for p in [_calistir(A.KOK), _calistir(k)]:
        o, e = p.communicate(timeout=400)
        L = [q for q in o.splitlines() if q.startswith("SONUC ")]
        assert L, e[-2000:]
        out.append(json.loads(L[0][6:]))
    return k, out


def test_yasak_dosyalar_kopyada_gercekten_yok(ikisi):
    k, _ = ikisi
    for q in ("veri/afet-rota/data", "veri/maras_gercek_yikik.geojson", "veri/afet-rota/data/model_isaret/maras.geojson"):
        assert not os.path.exists(os.path.join(k, q))


def test_yasak_dosya_acilmiyor(ikisi):
    for r in ikisi[1]:
        assert r["yasak_acilan"] == [] and r["hata"] is None


def test_dosyalar_yokken_sonuc_ayni(ikisi):
    k, (a, b) = ikisi
    assert b["kok"] == k and a["kok"] == A.KOK
    for q in ("kapat", "belirsiz", "uz", "yollar", "kapali"):
        assert a[q] == b[q], q
    assert a["kapat"] > 50 and a["kapali"] > 100
    assert a["uz"] and a["yollar"]                          # istekte gercekten rota var: None == None ile gecilmesin
    assert a["kare"] == b["kare"] == 121                    # butun alan tarandi


def test_kopyanin_kodu_asil_klasore_donmez(ikisi):
    k, (_, b) = ikisi
    assert b["dosyalar"] and all(f.startswith(os.path.realpath(k) + os.sep) for f in b["dosyalar"])


def test_gercek_rota_surecinde_yuklenmiyor(ikisi):
    for r in ikisi[1]:
        assert not {"canli.gercek", "canli.sahne", "canli.surus", "canli.denetim_model"} & set(r["moduller"])


def test_izleyici_calisiyor(tmp_path):
    """Denetimin kendisi: yasak dosya acilirsa gercekten yakalanir."""
    f = tmp_path / "maras.geojson"
    f.write_text("{}")
    k = KOD.split("import numpy")[0] + "open(%r).read(); print(len(acilan))" % str(f)
    r = subprocess.run([sys.executable, "-c", k, json.dumps(YASAK)], capture_output=True, text=True)
    assert r.stdout.strip() == "1"
