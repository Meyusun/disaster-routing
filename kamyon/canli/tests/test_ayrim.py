"""Rota tarafi 3B gercegi bilmez: kaynak kodda ice aktarma ve dosya adi denetimi."""
import ast
import os

BURA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROTA_TARAFI = ("alan.py", "model.py", "rota.py", "yolagi.py", "erisim.py", "surucu.py", "hizli_rota.py", "altlik.py", "sunucu.py", "surus_bagi.py", "indir.py", "kayma.py")
GERCEK = {"canli.gercek", "canli.sahne", "sim_carla", "canli.denetim_model"}
YASAK_AD = ("maras.geojson", "islahiye.geojson", "gercek_yikik", "emsr", "model_isaret/", "maras_yollar")


def _ice_aktarilan(yol):
    for n in ast.walk(ast.parse(open(yol, encoding="utf-8").read())):
        if isinstance(n, ast.Import):
            yield from (a.name for a in n.names)
        elif isinstance(n, ast.ImportFrom) and n.module:
            yield n.module
            yield from (n.module + "." + a.name for a in n.names)


def test_rota_tarafi_gercegi_ice_aktarmaz():
    for f in ROTA_TARAFI:
        I = set(_ice_aktarilan(os.path.join(BURA, f)))
        assert not {i for i in I for g in GERCEK if i == g or i.startswith(g + ".")}, f


def test_rota_tarafinda_hazir_hasar_adi_gecmez():
    for f in ROTA_TARAFI:
        agac = ast.parse(open(os.path.join(BURA, f), encoding="utf-8").read())
        belge = {id(n.body[0].value) for n in ast.walk(agac) if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef)) and n.body and isinstance(n.body[0], ast.Expr)}
        for n in ast.walk(agac):
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in belge:
                assert not any(q in n.value.lower() for q in YASAK_AD), (f, n.value)


def test_3b_enkaz_model_isaretinden_konmaz():
    for f in ("gercek.py", "sahne.py"):
        I = set(_ice_aktarilan(os.path.join(BURA, f)))
        assert not {i for i in I if i.startswith(("canli.model", "canli.rota", "araclar.maras", "dr.model_isaret"))}, f


def test_rota_motoru_surucu_surecini_bilmez():
    """rota.py ve model.py ne sahneyi, ne surucu surecini, ne koprusunu ice aktarir: engel bilgisi oraya hicbir yoldan ulasmaz."""
    for f in ("rota.py", "model.py", "yolagi.py", "erisim.py", "surucu.py", "hizli_rota.py"):
        I = set(_ice_aktarilan(os.path.join(BURA, f)))
        assert not {i for i in I if i.startswith(("canli.surus", "canli.surus_bagi", "canli.carla_sim", "canli.sunucu"))}, f
