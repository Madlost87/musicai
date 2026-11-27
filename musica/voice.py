"""Voce di una canzone: parole -> campioni (espeak-ng) -> plugin LV2 voce_<canzone> con i campioni dentro.

Stessa preparazione e stesso trattamento della voce di industrial (snd_voice nello sketch, voxvoice in
faust/industrial.lib): ricampiona a 44.1 kHz, toglie il silenzio iniziale, taglia alla durata massima della
parola, normalizza; il plugin fa megafono, saturazione, bitcrush e sfumatura.
I campioni restano in samples/<canzone>/ (si rigenerano se mancano). Il plugin si ricompila solo se cambia qualcosa.
"""
import hashlib
import os
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, resample_poly, sosfilt

from .instruments import LV2_DIR, ROOT, voice_plugin
from .score import slug

SR_SAMPLES = 44100
ESPEAK = ["espeak-ng", "-v", "it", "-p", "20", "-s", "150", "-a", "180"]   # come samples/voce_*.wav di industrial


def sample_path(song, word):
    return ROOT / "samples" / song.name / f"voce_{slug(word)}.wav"


def prepare(path, max_seconds):
    """Il campione pronto per il plugin: 44.1 kHz, senza silenzio iniziale, tagliato, picco 1."""
    with wave.open(str(path), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767
        x = resample_poly(x, SR_SAMPLES, w.getframerate())
    start = int(np.argmax(np.abs(x) > 0.02))
    x = x[start: start + int(max_seconds * SR_SAMPLES)]
    return x / np.max(np.abs(x))


def treated_peak(x):
    """Picco dopo il trattamento del plugin (megafono, tanh, bitcrush, sfumatura): serve a portarlo a 0.5."""
    y = sosfilt(butter(3, [250, 3500], "bandpass", fs=SR_SAMPLES, output="sos"), x)
    y = np.tanh(3 * y)
    held = np.repeat(y[::3], 3)[: len(y)]
    y = 0.7 * y + 0.3 * np.round(held * 16) / 16
    fade = int(0.02 * SR_SAMPLES)
    y[-fade:] *= np.linspace(1, 0, fade)
    return np.max(np.abs(y))


def samples_lib(words_prepared):
    """Testo Faust della libreria dei campioni (voxStarts, voxLens, voxNorm, voxTable)."""
    table, starts, lens, norms = [], [], [], []
    for x in words_prepared:
        starts.append(len(table))
        lens.append(len(x))
        norms.append(0.5 / treated_peak(x))
        table.extend(x.tolist())
    return ("// GENERATO da musica/voice.py, non modificare a mano.\n"
            f"voxStarts = ({', '.join(map(str, starts))});\n"
            f"voxLens = ({', '.join(map(str, lens))});\n"
            f"voxNorm = ({', '.join(f'{v:.6g}' for v in norms)});\n"
            f"voxTable = waveform{{{','.join(f'{v:.6g}' for v in table)}}};\n")


def dsp_source(song, track):
    name = voice_plugin(song)
    words = ", ".join(f"{48 + i} = {w}" for i, w in enumerate(track.words))
    return f'''// {name} — GENERATO da musica/voice.py per la canzone "{song.name}". Note: {words}.
// Come industrial_voice.dsp, con le parole di questa canzone. Uscite: stereo, mandata riverbero, mandata delay.
declare name "{name}";
declare author "musicaai";
declare nvoices "16";  // il plugin parte con meta' voci (8)

import("stdfaust.lib");
il = library("industrial.lib");
vs = library("{name}_samples.lib");

freq = hslider("freq", 440, 20, 20000, 0.01);
gain = hslider("gain", 0.5, 0, 1, 0.001);
gate = button("gate");

mode = hslider("[0] reverb mode (0 normale, 1 breakdown) [midi:ctrl 91]", 0, 0, 1, 1);
level = hslider("[1] level", 1, 0, 2, 0.01);

process = il.voxvoice(vs.voxStarts, vs.voxLens, vs.voxNorm, vs.voxTable, freq, gain, gate, mode)
          : *(level), *(level), *(level), _;
'''


def build(song, log=print):
    """Genera campioni e plugin voce della canzone se serve. Restituisce il nome del plugin (o None senza voce)."""
    tracks = [t for t in song.tracks if t.instrument == "voice"]
    if not tracks:
        return None
    track = tracks[0]
    name = voice_plugin(song)
    prepared = []
    for word, max_s in track.words.items():
        path = sample_path(song, word)
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(ESPEAK + ["-w", str(path), word], check=True)
            log(f"  voce: generato {path.relative_to(ROOT)}")
        prepared.append(prepare(path, max_s))

    work = ROOT / "build" / "voices" / name
    work.mkdir(parents=True, exist_ok=True)
    lib, dsp = samples_lib(prepared), dsp_source(song, track)
    arch = ROOT / "build" / "faust-arch" / "lv2.cpp"
    engine = (ROOT / "faust" / "industrial.lib").read_text()
    digest = hashlib.sha256((lib + dsp + engine + arch.read_text()).encode()).hexdigest()
    stamp = work / "hash"
    installed = LV2_DIR / f"{name}.lv2" / f"{name}.so"
    if stamp.exists() and stamp.read_text() == digest and installed.exists():
        log(f"  voce: plugin {name} gia' aggiornato")
        return name

    (work / f"{name}_samples.lib").write_text(lib)
    (work / f"{name}.dsp").write_text(dsp)
    shutil.copy(ROOT / "faust" / "industrial.lib", work / "industrial.lib")
    log(f"  voce: compilo {name} ({len(track.words)} parole) ...")
    env = dict(os.environ, FAUSTLIB=str(arch.parent))
    r = subprocess.run(["faust2lv2", f"{name}.dsp"], cwd=work, env=env, capture_output=True, text=True)
    bundle = work / f"{name}.lv2"
    if r.returncode != 0 or not bundle.exists():
        raise SystemExit(f"compilazione di {name} fallita:\n{r.stdout[-1500:]}\n{r.stderr[-1500:]}")
    LV2_DIR.mkdir(exist_ok=True)
    if (LV2_DIR / f"{name}.lv2").exists():
        shutil.rmtree(LV2_DIR / f"{name}.lv2")
    shutil.copytree(bundle, LV2_DIR / f"{name}.lv2")
    shutil.rmtree(bundle)
    stamp.write_text(digest)
    log(f"  voce: plugin {name} installato in {LV2_DIR}")
    return name
