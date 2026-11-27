# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Incorpora i campioni della voce (samples/voce_*.wav) nel plugin Faust come tabella di numeri.

Perche': i plugin LV2 di Faust non caricano file audio (la primitiva `soundfile` li' e' vuota),
e una tabella dentro il plugin funziona ovunque, anche senza interfaccia e su altre macchine.

Fa la stessa preparazione di snd_voice() in sketches/industrial.py: ricampiona a 44.1 kHz, toglie il
silenzio iniziale, taglia a VOICE_MAX, normalizza. Il trattamento (megafono, tanh, bitcrush, sfumatura)
lo fa il plugin; qui calcolo solo il volume finale (voxNorm) che lo sketch ottiene normalizzando a 0.5.

Uscita: faust/industrial_voice_samples.lib (generato, non modificare a mano).
Uso:  uv run tools/make_voice_lib.py
"""
import importlib.util
import wave
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "faust" / "industrial_voice_samples.lib"
SYLLABLES = ("tu", "ki", "bam")   # note 48, 49, 50


def load_sketch():
    spec = importlib.util.spec_from_file_location("industrial", ROOT / "sketches" / "industrial.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def prepared(sk, syl):
    """Il campione come lo usa snd_voice() prima del trattamento."""
    path = sk.SAMPLES / f"voce_{syl}.wav"
    if not path.exists():
        sk.snd_voice(syl)            # lo sketch lo rigenera con espeak-ng
    with wave.open(str(path), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767
        x = resample_poly(x, sk.SR, w.getframerate())
    start = np.argmax(np.abs(x) > 0.02)
    x = x[start: start + int(sk.VOICE_MAX[syl] * sk.SR)]
    return x / np.max(np.abs(x))


def main():
    sk = load_sketch()
    table, starts, lens, norms = [], [], [], []
    for syl in SYLLABLES:
        x = prepared(sk, syl)
        final = sk.snd_voice(syl)                       # quello che suona lo sketch
        # stesso trattamento senza la normalizzazione finale: il rapporto e' il volume da dare al plugin
        y = sk.filt(x, "bandpass", [250, 3500], order=3)
        y = np.tanh(3 * y)
        held = np.repeat(y[::3], 3)[: len(y)]
        y = 0.7 * y + 0.3 * np.round(held * 16) / 16
        fade = int(0.02 * sk.SR)
        y[-fade:] *= np.linspace(1, 0, fade)
        assert np.allclose(y / np.max(np.abs(y)) * 0.5, final), f"trattamento diverso da snd_voice per {syl}"
        starts.append(len(table))
        lens.append(len(x))
        norms.append(0.5 / np.max(np.abs(y)))
        table.extend(x.tolist())

    body = ",".join(f"{v:.6g}" for v in table)
    OUT.write_text(
        "// industrial_voice_samples.lib — GENERATO da tools/make_voice_lib.py, non modificare a mano.\n"
        "// Campioni della voce a 44.1 kHz (tu, ki, bam), gia' rifilati e normalizzati come in snd_voice().\n"
        f"voxStarts = ({', '.join(map(str, starts))});\n"
        f"voxLens = ({', '.join(map(str, lens))});\n"
        f"voxNorm = ({', '.join(f'{v:.6g}' for v in norms)});\n"
        f"voxTable = waveform{{{body}}};\n")
    print(f"Scritto {OUT.relative_to(ROOT)}: {len(table)} campioni "
          + ", ".join(f"{s} {n / sk.SR:.2f} s" for s, n in zip(SYLLABLES, lens)))


if __name__ == "__main__":
    main()
