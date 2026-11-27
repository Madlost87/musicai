#!/usr/bin/env bash
# Prova che il giro e' replicabile solo con gli script (lo lancia `make da-zero NAME=<canzone>`).
#
# Copia i sorgenti del progetto in una cartella nuova, senza niente di generato (build/, renders/, midi/, plugin
# compilati) e usa una "casa" vuota: niente ~/.lv2 (plugin e preset installati), niente impostazioni di Ardour.
# Poi lancia soltanto `make song NAME=<canzone>`: plugin compilati da zero, voce, render, sessione Ardour, export
# e confronto. Deve finire con "OK, la DAW suona come il render". Non tocca il progetto vero ne' la casa vera.
# Se va bene cancella la cartella di prova, se no la lascia per guardarci dentro.
# Servono solo i programmi del sistema (make check) e internet se uv non ha gia' i pacchetti Python.
set -euo pipefail
name=${1:?uso: tools/da_zero.sh <canzone in songs/>}
root=$(cd "$(dirname "$0")/.." && pwd)
real_home=$HOME
uv_cache=${UV_CACHE_DIR:-$real_home/.cache/uv}                      # pacchetti Python gia' scaricati
uv_python=${UV_PYTHON_INSTALL_DIR:-$real_home/.local/share/uv/python}
work=$(mktemp -d "${TMPDIR:-/tmp}/musicaai-da-zero.XXXXXX")
echo "== cartella di prova: $work"
rsync -a --exclude '/build/' --exclude '/renders/' --exclude '/midi/' --exclude '.venv/' --exclude '__pycache__/' \
    --exclude '/faust/*.lv2/' --exclude '/faust/industrial_voice_samples.lib' --exclude '*.bak' --exclude '*.pending' \
    "$root/" "$work/progetto/"
mkdir -p "$work/casa"
cd "$work/progetto"
start=$(date +%s)
if HOME="$work/casa" UV_CACHE_DIR="$uv_cache" UV_PYTHON_INSTALL_DIR="$uv_python" make song NAME="$name"; then
    echo "== replicabile da zero: OK ($(( $(date +%s) - start )) s, sorgenti puliti e casa vuota)"
    rm -rf "$work"
else
    echo "== NON replicabile da zero: guarda in $work"
    exit 1
fi
