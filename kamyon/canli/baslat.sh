#!/bin/bash
# Canli deprem rota sistemi: sunucu + CARLA + tarayici. Kapatmak icin bu pencerede Ctrl+C ya da pencereyi kapat: hepsi kapanir.
#   bash canli/baslat.sh             her sey
#   bash canli/baslat.sh --surussuz  yalniz harita, tarama ve rota (CARLA acilmaz)
cd "$(dirname "$(readlink -f "$0")")/.." || exit 1
PORT=8780
mkdir -p logs/canli
[ -x ortam_canli/bin/python ] || { echo "Ortam yok: bash canli/kur.sh"; exit 1; }
[ -f veri/canli/model/temiz_seed1.pth ] || { echo "Model dosyasi yok: veri/canli/model/temiz_seed1.pth (canli/KULLANIM.md)"; exit 1; }
if (: < /dev/tcp/127.0.0.1/$PORT) 2>/dev/null; then echo "Sistem zaten acik: http://127.0.0.1:$PORT"; xdg-open "http://127.0.0.1:$PORT" >/dev/null 2>&1; exit 0; fi
[ -f veri/canli/kayma.json ] || { canli/py -m canli.indir && canli/py -m canli.kayma || exit 1; }

canli/py -u -m canli.sunucu "$@" > logs/canli/sunucu.log 2>&1 &
SUNUCU=$!
kapat() { trap - EXIT INT TERM HUP; echo; echo "Kapatiliyor (sunucu ve CARLA)..."; kill -TERM $SUNUCU 2>/dev/null; wait $SUNUCU 2>/dev/null; echo "Kapandi."; exit 0; }
trap kapat EXIT INT TERM HUP
for _ in $(seq 60); do
  (: < /dev/tcp/127.0.0.1/$PORT) 2>/dev/null && break
  kill -0 $SUNUCU 2>/dev/null || { echo "Sunucu acilamadi:"; tail -5 logs/canli/sunucu.log; exit 1; }
  sleep 0.5
done
echo "Sayfa: http://127.0.0.1:$PORT   (harita yarim dakikada, 3B sehir 1-2 dakikada hazir olur)"
echo "Kapatmak icin Ctrl+C"
[ -z "$TARAYICI_ACMA" ] && xdg-open "http://127.0.0.1:$PORT" >/dev/null 2>&1
wait $SUNUCU
