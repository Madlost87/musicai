# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Misura i livelli di un render sezione per sezione (RMS in dBFS, totale e per bande).

Serve a controllare un mix senza doverlo ascoltare: una sezione che dovrebbe calare
e non cala, o uno strumento coperto nella sua banda, si vedono qui.

Uso:  uv run tools/levels.py                         -> renders/industrial.wav con le sezioni dello sketch
      uv run tools/levels.py renders/altro.wav --bpm 128 --bars 8
"""
import argparse
import importlib.util
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

ROOT = Path(__file__).resolve().parent.parent
BANDS = {"sub <100": (None, 100), "synth 150-400": (150, 400), "voce 600-3k": (600, 3000), "aspro 2-6k": (2000, 6000)}


def db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def band(x, lo, hi, sr):
    if lo is None:
        sos = butter(4, hi, "lowpass", fs=sr, output="sos")
    else:
        sos = butter(4, [lo, hi], "bandpass", fs=sr, output="sos")
    return sosfilt(sos, x)


def sketch_sections():
    path = ROOT / "sketches" / "industrial.py"
    spec = importlib.util.spec_from_file_location("industrial", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.BPM, [(s[0], s[1]) for s in mod.SECTIONS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("wav", nargs="?", default=str(ROOT / "renders" / "industrial.wav"))
    ap.add_argument("--bpm", type=float, help="senza: usa BPM e sezioni di sketches/industrial.py")
    ap.add_argument("--bars", type=int, default=8, help="con --bpm: lunghezza dei blocchi da misurare")
    args = ap.parse_args()

    with wave.open(args.wav, "rb") as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, ch).mean(1) / 32767

    if args.bpm:
        bpm = args.bpm
        n = int(len(x) / sr / (240 / bpm) // args.bars)
        sections = [(f"battute {i * args.bars + 1}-{(i + 1) * args.bars}", args.bars) for i in range(n)]
    else:
        bpm, sections = sketch_sections()
    bar = 240 / bpm

    bands = {name: band(x, lo, hi, sr) for name, (lo, hi) in BANDS.items()}
    print(f"{args.wav}: {len(x) / sr:.1f} s, picco {np.max(np.abs(x)):.3f}")
    print(f"{'inizio':>6} {'sezione':14s} {'totale':>7} " + " ".join(f"{b:>14s}" for b in BANDS))
    start = 0
    for name, nbars in sections:
        sl = slice(int(start * bar * sr), int((start + nbars) * bar * sr))
        t = start * bar
        print(f"{int(t // 60)}:{int(t % 60):02d}   {name:14s} {db(x[sl]):7.1f} "
              + " ".join(f"{db(bands[b][sl]):14.1f}" for b in BANDS))
        start += nbars


if __name__ == "__main__":
    main()
