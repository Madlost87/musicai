# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Techno industrial a 130 BPM costruita sul fraseggio
"tu-ki tu-ki bam bam, tu-ki tu-ki tu-ki bam bam".

Tutti i suoni sono sintetizzati qui (niente soundfont):
  tu  = colpo metallico basso       ki  = click metallico acuto
  bam = impatto distorto con lamiera e coda di riverbero

Uso:  uv run sketches/industrial_v1.py           -> renders/industrial_v1.wav
      uv run sketches/industrial_v1.py --play    -> genera e ascolta
"""
import argparse
import subprocess
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
BPM = 130
STEP = 60 / BPM / 4          # un sedicesimo, in secondi
BAR = 16 * STEP
rng = np.random.default_rng(130)

# ---------------------------------------------------------------- fraseggio
# posizioni in sedicesimi dentro la battuta
PHRASE_A = [(0, "tu"), (2, "ki"), (4, "tu"), (6, "ki"), (8, "bam"), (12, "bam")]                     # tu-ki tu-ki bam bam
PHRASE_B = [(0, "tu"), (2, "ki"), (4, "tu"), (6, "ki"), (8, "tu"), (10, "ki"), (12, "bam"), (14, "bam")]  # tu-ki tu-ki tu-ki bam bam

# struttura: (nome, battute, parti attive)
SECTIONS = [
    ("intro",      8, {"kick", "rumble", "hat8"}),
    ("tease",      8, {"kick", "rumble", "hat16", "tuki"}),                 # solo tu-ki, i bam mancano
    ("main",      16, {"kick", "rumble", "hat16", "ohat", "phrase"}),
    ("breakdown",  6, {"drone", "bam_only", "big_verb"}),
    ("build",      2, {"drone", "riser", "ki_roll"}),
    ("peak",      16, {"kick", "rumble", "hat16", "ohat", "phrase", "clank", "drone_low"}),
    ("outro",      7, {"kick", "rumble", "phrase", "hat8"}),
    ("end",        1, {"last_bam"}),
]


# ---------------------------------------------------------------- utilità DSP
def t_(dur):
    return np.arange(int(dur * SR)) / SR


def decay(n, tau):
    return np.exp(-np.arange(n) / SR / tau)


def filt(x, kind, f, order=2):
    return sosfilt(butter(order, f, kind, fs=SR, output="sos"), x)


def osc(freq_curve):
    return np.sin(2 * np.pi * np.cumsum(freq_curve) / SR)


def metal(base, ratios, tau, dur):
    """Parziali inarmoniche: il suono di una lamiera colpita."""
    t = t_(dur)
    x = sum(np.sin(2 * np.pi * base * r * t + rng.uniform(0, 2 * np.pi)) / np.sqrt(i + 1)
            for i, r in enumerate(ratios))
    return x * decay(len(t), tau)


def noise(n):
    return rng.standard_normal(n)


# ---------------------------------------------------------------- suoni
def snd_kick():
    t = t_(0.45)
    body = osc(45 + 110 * np.exp(-t / 0.03)) * decay(len(t), 0.17)
    click = filt(noise(len(t)), "highpass", 2500) * decay(len(t), 0.004) * 0.6
    return np.tanh(3.5 * (body + click)) * 0.9


def snd_tu():
    t = t_(0.2)
    body = osc(200 * (1 + 0.7 * np.exp(-t / 0.012))) * decay(len(t), 0.07)
    plate = metal(196, [1, 1.47, 2.09, 2.76, 3.52], 0.06, 0.2) * 0.45
    return np.tanh(2.8 * (body + plate)) * 0.75


def snd_ki():
    t = t_(0.1)
    plate = metal(2350, [1, 1.34, 1.79, 2.41, 2.93], 0.03, 0.1)
    hiss = filt(noise(len(t)), "highpass", 5000) * decay(len(t), 0.012)
    return np.tanh(2.2 * (0.6 * plate + 0.9 * hiss)) * 0.5


def snd_bam():
    t = t_(1.0)
    body = osc(38 + 120 * np.exp(-t / 0.045)) * decay(len(t), 0.28)
    clang = metal(87, [1, 2.76, 5.40, 8.93, 13.3], 0.4, 1.0) * 0.55
    crack = filt(noise(len(t)), "bandpass", [300, 4500]) * decay(len(t), 0.07) * 0.9
    return np.tanh(4.5 * (body + clang + crack)) * 0.95


def snd_hat(tau):
    n = int(0.25 * SR)
    x = filt(noise(n), "highpass", 7500, order=4) + metal(3100, [1, 1.41, 1.93], tau, 0.25) * 0.2
    return x * decay(n, tau) * 0.35


def snd_clank():
    return np.tanh(2 * metal(523, [1, 1.63, 2.38, 3.17], 0.05, 0.15)) * 0.3


def reverb_ir(seconds, seed):
    g = np.random.default_rng(seed)
    n = int(seconds * SR)
    ir = g.standard_normal(n) * decay(n, seconds / 5)
    ir = filt(ir, "lowpass", 6000)
    return ir / np.sqrt(np.sum(ir ** 2))


# ---------------------------------------------------------------- mix
class Mixer:
    def __init__(self, seconds):
        n = int(seconds * SR)
        self.dry = np.zeros((2, n))
        self.send = np.zeros(n)          # mandata al riverbero
        self.kick_bus = np.zeros(n)      # alimenta il rumble
        self.kicks = np.zeros(n)         # impulsi per il sidechain

    def place(self, x, when, gain=1.0, pan=0.0, send=0.0):
        i = int(when * SR)
        x = x[: max(0, self.dry.shape[1] - i)] * gain
        left, right = np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)
        self.dry[0, i:i + len(x)] += x * left
        self.dry[1, i:i + len(x)] += x * right
        self.send[i:i + len(x)] += x * send


def render():
    bars = sum(b for _, b, _ in SECTIONS)
    length = bars * BAR + 4.0
    mx = Mixer(length)

    kick, tu, ki, bam, clank = snd_kick(), snd_tu(), snd_ki(), snd_bam(), snd_clank()
    hat_closed, hat_open = snd_hat(0.018), snd_hat(0.09)
    sounds = {"tu": (tu, -0.25), "ki": (ki, 0.3), "bam": (bam, 0.0)}
    drone_regions = []

    bar = 0
    for _name, nbars, parts in SECTIONS:
        for k in range(nbars):
            t0 = bar * BAR
            at = lambda step: t0 + step * STEP  # noqa: E731
            phrase = PHRASE_A if bar % 2 == 0 else PHRASE_B

            if "kick" in parts:
                for beat in range(4):
                    mx.place(kick, at(beat * 4))
                    i = int(at(beat * 4) * SR)
                    mx.kick_bus[i:i + len(kick)] += kick[: len(mx.kick_bus) - i]
                    mx.kicks[i] = 1.0
            if "hat8" in parts:
                for s in (2, 6, 10, 14):
                    mx.place(hat_closed, at(s), 0.9, pan=0.15)
            if "hat16" in parts:
                for s in range(16):
                    mx.place(hat_closed, at(s), 0.9 if s % 2 else 0.5, pan=0.15 if s % 2 else -0.15)
            if "ohat" in parts:
                for s in (2, 6, 10, 14):
                    mx.place(hat_open, at(s), 0.7, pan=-0.1, send=0.1)
            if "clank" in parts:
                for s in (3, 7, 11, 13):
                    mx.place(clank, at(s), 1.0, pan=0.5 if s % 2 else -0.5, send=0.2)

            # il fraseggio
            if "phrase" in parts or "tuki" in parts or "bam_only" in parts:
                for s, name in phrase:
                    if name == "bam" and "tuki" in parts:
                        continue
                    if name != "bam" and "bam_only" in parts:
                        continue
                    x, pan = sounds[name]
                    verb = 0.35 if "big_verb" in parts else (0.15 if name == "bam" else 0.05)
                    gain = 0.6 if "bam_only" in parts else 1.0
                    mx.place(x, at(s), gain, pan=pan, send=verb)
            if "ki_roll" in parts:            # rullata di ki che accelera verso il peak
                step = 2 if k == 0 else 1
                for s in range(0, 16, step):
                    progress = (k + s / 16) / 2
                    mx.place(ki, at(s), 0.3 + 0.7 * progress, pan=0.3 * np.sin(s), send=0.2)
            if "riser" in parts and k == 0:
                n = int(2 * BAR * SR)
                ramp = np.linspace(0, 1, n) ** 2
                sweep = osc(np.geomspace(150, 3000, n)) * 0.15
                hiss = filt(noise(n), "highpass", 1500) * 0.25
                mx.place(np.tanh(2 * (sweep + hiss)) * ramp, t0, 0.8, send=0.3)
            if "last_bam" in parts and k == 0:
                mx.place(bam, t0, 1.0, send=0.6)
                mx.place(ki, t0 + 3 * STEP, 0.4, pan=0.4, send=0.5)

            if bar == 40:                       # impatto all'ingresso del peak
                crash = filt(noise(int(2 * SR)), "highpass", 3000) * decay(int(2 * SR), 0.5) * 0.35
                mx.place(crash, t0, 1.0, send=0.4)
            if "drone" in parts or "drone_low" in parts:
                drone_regions.append((t0, 0.3 if "drone" in parts else 0.15))
            bar += 1

    # drone: seghe scordate su Sol e La bemolle, la seconda minore lo rende cupo
    for t0, level in drone_regions:
        t = t_(BAR)
        x = sum(2 * ((f * t + rng.uniform()) % 1) - 1 for f in (49.0, 49.4, 73.4, 103.8, 104.3))
        x = filt(x, "lowpass", 450)
        x = np.tanh(1.5 * x / np.max(np.abs(x))) * level * 0.35
        fade = np.minimum(1, np.minimum(t / 0.05, (BAR - t) / 0.05))
        mx.place(x * fade, t0, send=0.2)

    # rumble: la cassa nel riverbero lungo, filtrata in basso e "pompata" dalla cassa stessa
    rumble = fftconvolve(mx.kick_bus, reverb_ir(2.5, 1))[: len(mx.kick_bus)]
    rumble = filt(rumble, "lowpass", 140, order=4)
    rumble = np.tanh(1.5 * rumble / np.max(np.abs(rumble))) * 0.4
    duck = fftconvolve(mx.kicks, decay(int(0.25 * SR), 0.12))[: len(mx.kicks)]
    rumble *= 1 - 0.95 * np.clip(duck, 0, 1)
    mx.dry += rumble

    # riverbero stereo
    wet = np.stack([fftconvolve(mx.send, reverb_ir(1.8, s))[: len(mx.send)] for s in (2, 3)])
    out = mx.dry + 0.5 * wet

    # master: taglio sotto 25 Hz, saturazione morbida, normalizzazione a -1 dBFS
    out = filt(out, "highpass", 25)
    out /= np.percentile(np.abs(out), 99.9)   # margine: solo i picchi più rari vengono saturati
    out = np.tanh(1.2 * out)
    out *= 10 ** (-1 / 20) / np.max(np.abs(out))
    return out, bars


def write_wav(path, stereo):
    pcm = (np.clip(stereo.T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--play", action="store_true", help="ascolta subito il risultato")
    args = ap.parse_args()

    path = Path(__file__).resolve().parent.parent / "renders" / "industrial_v1.wav"
    path.parent.mkdir(exist_ok=True)
    out, bars = render()
    write_wav(path, out)
    print(f"Scritto {path.name}: {bars} battute, {BPM} BPM, {out.shape[1] / SR:.0f} s")
    if args.play:
        subprocess.run(["pw-play", str(path)], check=True)


if __name__ == "__main__":
    main()
