#!/bin/bash
# Ortam ve veriyi sifirdan kurar (internet gerekir; ortam ~7 GB, veri ~2 GB). Var olan yeniden yapilmaz.
set -e
cd "$(dirname "$(readlink -f "$0")")/.."
unset PYTHONPATH
UV=ortam_uv/bin/uv
if [ ! -x ortam_canli/bin/python ]; then
  $UV venv ortam_canli --python /usr/bin/python3.10
  $UV pip install --no-cache --python ortam_canli/bin/python torch==2.9.1 torchvision==0.24.1 --index-url https://download.pytorch.org/whl/cu126
  $UV pip install --no-cache --python ortam_canli/bin/python -r canli/gerekenler.txt
fi
canli/py -m canli.indir                                  # uydu, bina yerleri, yollar
[ -f veri/canli/kayma.json ] || canli/py -m canli.kayma
for a in tir kucuk; do [ -f veri/canli/harita/erisim_$a.json ] || canli/py -m canli.erisim $a; done    # tir ~15 dakika
echo "Kurulum tamam: bash canli/baslat.sh"
