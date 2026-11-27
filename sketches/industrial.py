# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Techno industrial a 130 BPM (~4 minuti) costruita sul fraseggio
"tu-ki tu-ki bam bam, tu-ki tu-ki tu-ki bam bam".

Tutti i suoni sono sintetizzati qui (niente soundfont):
  tu    = colpo metallico basso       ki   = click metallico acuto
  bam   = impatto corto e sordo, con lamiera (poca distorsione)
  synth = basso cupo intorno a Sol3 (196 Hz), senza sub, con grana (bitcrush) e delay
  voce  = sillabe "tu", "ki", "bam" campionate (espeak-ng) e trattate
  shaker a basso volume

Uso:  uv run sketches/industrial.py           -> renders/industrial.wav
      uv run sketches/industrial.py --play    -> genera e ascolta
(La versione da 2 minuti senza synth e' in sketches/industrial_v1.py)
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
# i due bam cadono sempre sui tempi 3 e 4 (stessa durata, stessa pausa);
# nella battuta B i tre tu-ki stanno nella prima meta' in sedicesimi
PHRASE_A = [(0, "tu"), (2, "ki"), (4, "tu"), (6, "ki"), (8, "bam"), (12, "bam")]                         # tu-ki tu-ki bam bam
PHRASE_B = [(0, "tu"), (1, "ki"), (2, "tu"), (3, "ki"), (4, "tu"), (5, "ki"), (8, "bam"), (12, "bam")]    # tu-ki tu-ki tu-ki bam bam
BAM_LENGTH = 1.5 * STEP  # bam corti e secchi (~0.17 s), tutti uguali

# ---------------------------------------------------------------- synth
# Sol frigio (Sol La♭ Si♭ Do Re Mi♭ Fa): stessa tonalita' cupa del drone
SCALE = [0, 1, 3, 5, 7, 8, 10]
ROOT = 55  # Sol3 = 196 Hz: un'ottava sotto, piu' cupo


def degree_to_midi(deg):
    octave, idx = divmod(deg, 7)
    return ROOT + 12 * octave + SCALE[idx]


# riff di 4 battute a frasi brevi, con pause che respirano:
#   battuta 1: motivo  | battuta 2: silenzio | battuta 3: motivo che sale | battuta 4: pausa, risposta breve
# (battuta, posizione in 16esimi, durata in 16esimi, grado della scala, strato)
# strato 1 = note portanti, 2 e 3 = note che si aggiungono durante l'entrata graduale
RIFF = [
    (0, 1, 1, 0, 1), (0, 3, 1, 0, 2), (0, 5, 3, 2, 1),
    (2, 1, 1, 0, 1), (2, 3, 1, 0, 3), (2, 5, 1, 2, 3), (2, 7, 3, 3, 2),
    (3, 9, 1, 2, 2), (3, 11, 1, 1, 3), (3, 13, 3, 0, 1),
]
ENTRY_BARS = 8  # battute in cui il synth entra piano, strato dopo strato

# struttura: (nome, battute, parti attive)
# "synth" indica anche riff e apertura del filtro: (trasposizione in gradi, cutoff inizio, cutoff fine, volume)
SECTIONS = [
    ("intro",       8, {"kick", "rumble", "hat8"}, None),
    ("tease",       8, {"voice8", "kick", "rumble", "hat16", "tuki", "shaker"}, None),
    ("main",       16, {"voice8", "kick", "rumble", "hat16", "ohat", "phrase", "shaker"}, None),
    ("synth in",   16, {"kick", "rumble", "hat16", "ohat", "phrase", "shaker"}, (0, 400, 3500, 1.0, "entry")),
    ("breakdown",   6, {"voice", "drone", "bam_only", "big_verb"}, (0, 2500, 900, 0.8)),
    ("build",       2, {"drone", "riser", "ki_roll"}, (0, 900, 4000, 0.8)),
    ("peak",       16, {"voice8", "kick", "rumble", "hat16", "ohat", "phrase", "clank", "drone_low", "shaker",
                        "impact"}, (0, 4000, 4000, 1.0)),
    ("bridge",      8, {"kick", "rumble", "hat8", "shaker"}, (-2, 1200, 2500, 1.0)),
    ("main 2",     16, {"voice8", "kick", "rumble", "hat16", "ohat", "phrase", "shaker", "impact"}, (-2, 2500, 4000, 1.0)),
    ("breakdown 2", 6, {"voice", "drone", "bam_only", "big_verb", "shaker"}, (-2, 3000, 700, 0.7)),
    ("build 2",     2, {"drone", "riser", "ki_roll"}, None),
    ("peak 2",     16, {"voice8", "kick", "rumble", "hat16", "ohat", "phrase", "clank", "drone_low", "shaker",
                        "impact"}, (0, 4500, 4500, 1.0)),
    ("outro",       7, {"voice8", "kick", "rumble", "phrase", "hat8", "shaker"}, (0, 3500, 400, 0.8)),
    ("end",         1, {"last_bam"}, None),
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


def saw(freq, t, phase=0.0):
    return 2 * ((freq * t + phase) % 1) - 1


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
    body = osc(38 + 120 * np.exp(-t / 0.045)) * decay(len(t), 0.09)
    clang = metal(87, [1, 2.76, 5.40, 8.93], 0.08, 1.0) * 0.4
    thud = filt(noise(len(t)), "bandpass", [150, 1200]) * decay(len(t), 0.035) * 0.35
    x = np.tanh(1.8 * (body + clang + thud))      # saturazione leggera, non graffiante
    return filt(x, "lowpass", 2200) * 0.95        # via gli acuti ruvidi


def snd_hat(tau):
    n = int(0.25 * SR)
    x = filt(noise(n), "highpass", 7500, order=4) + metal(3100, [1, 1.41, 1.93], tau, 0.25) * 0.2
    return x * decay(n, tau) * 0.35


def snd_clank():
    return np.tanh(2 * metal(523, [1, 1.63, 2.38, 3.17], 0.05, 0.15)) * 0.3


def snd_shaker():
    """Grani di rumore con attacco morbido: un po' diversi ogni volta."""
    n = int(0.09 * SR)
    t = np.arange(n) / SR
    env = np.minimum(1, t / 0.006) * np.exp(-np.maximum(0, t - 0.006) / 0.03)
    x = filt(filt(noise(n), "highpass", 4500, order=4), "lowpass", 11000)
    return x * env * 0.3


def snd_synth(midi, dur, cutoff):
    """Basso 'alto': seghe scordate + quadra, filtro a pizzico, grana bitcrush, niente sub."""
    f = 440 * 2 ** ((midi - 69) / 12)
    total = dur + 0.06
    t = t_(total)
    raw = 0.4 * saw(f * 1.004, t) + 0.4 * saw(f * 0.996, t, 0.3) + 0.3 * np.sign(np.sin(2 * np.pi * f / 2 * t))
    bright = filt(raw, "lowpass", min(cutoff * 2, 16000))
    dark = filt(raw, "lowpass", cutoff)
    pluck = np.exp(-t / 0.05)
    x = dark * (1 - pluck) + bright * pluck
    # "sabbia": campionamento ridotto + quantizzazione, piu' un filo di fruscio
    held = np.repeat(x[::4], 4)[: len(x)]
    crushed = np.round(held * 24) / 24
    x = 0.6 * x + 0.4 * crushed + 0.025 * filt(noise(len(x)), "lowpass", 3000)
    # inviluppo: attacco rapido, leggero calo, rilascio breve
    env = np.minimum(1, t / 0.003) * (0.65 + 0.35 * np.exp(-t / 0.08))
    env *= np.clip((total - t) / 0.03, 0, 1)
    x = np.tanh(2.2 * x * env)
    x = filt(x, "lowpass", 2500)             # niente spigoli acuti
    return filt(x, "highpass", 90) * 0.7     # via il sub, resta il corpo


SAMPLES = Path(__file__).resolve().parent.parent / "samples"
VOICE_MAX = {"tu": 0.2, "ki": 0.2, "bam": 0.4}   # stanno dentro un ottavo (tu, ki) e un quarto (bam)


def snd_voice(syllable):
    """Sillaba campionata (espeak-ng, voce italiana) trattata in stile industrial."""
    from scipy.signal import resample_poly
    path = SAMPLES / f"voce_{syllable}.wav"
    if not path.exists():   # il campione si rigenera se manca
        SAMPLES.mkdir(exist_ok=True)
        subprocess.run(["espeak-ng", "-v", "it", "-p", "20", "-s", "150", "-a", "180",
                        "-w", str(path), syllable], check=True)
    with wave.open(str(path), "rb") as w:
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32767
        x = resample_poly(x, SR, w.getframerate())
    start = np.argmax(np.abs(x) > 0.02)            # via il silenzio iniziale: la sillaba parte a tempo
    x = x[start: start + int(VOICE_MAX[syllable] * SR)]
    x = x / np.max(np.abs(x))
    x = filt(x, "bandpass", [250, 3500], order=3)  # megafono
    x = np.tanh(3 * x)                              # saturazione
    held = np.repeat(x[::3], 3)[: len(x)]
    x = 0.7 * x + 0.3 * np.round(held * 16) / 16    # un po' di bitcrush
    fade = int(0.02 * SR)
    x[-fade:] *= np.linspace(1, 0, fade)
    return x / np.max(np.abs(x)) * 0.5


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
        self.delay = np.zeros(n)         # mandata al delay del synth
        self.kick_bus = np.zeros(n)      # alimenta il rumble
        self.kicks = np.zeros(n)         # impulsi per il sidechain

    def place(self, x, when, gain=1.0, pan=0.0, send=0.0, delay=0.0):
        i = int(when * SR)
        x = x[: max(0, self.dry.shape[1] - i)] * gain
        left, right = np.sqrt((1 - pan) / 2), np.sqrt((1 + pan) / 2)
        self.dry[0, i:i + len(x)] += x * left
        self.dry[1, i:i + len(x)] += x * right
        self.send[i:i + len(x)] += x * send
        self.delay[i:i + len(x)] += x * delay


def render(mute=(), master=True):
    """mute: parti da silenziare ("synth", "voice"), per confronti con i plugin.
    master=False: restituisce il mix prima del master (serve a tarare faust/industrial_master.dsp)."""
    bars = sum(s[1] for s in SECTIONS)
    length = bars * BAR + 4.0
    mx = Mixer(length)

    kick, tu, ki, bam, clank = snd_kick(), snd_tu(), snd_ki(), snd_bam(), snd_clank()
    hat_closed, hat_open = snd_hat(0.018), snd_hat(0.09)
    shakers = [snd_shaker() for _ in range(6)]
    n_bam = int(BAM_LENGTH * SR)
    bam_gate = np.ones(n_bam)
    bam_gate[-int(0.03 * SR):] = np.linspace(1, 0, int(0.03 * SR))
    bam_note = bam[:n_bam] * bam_gate                 # tutti i bam della stessa lunghezza
    sounds = {"tu": (tu, -0.25), "ki": (ki, 0.3), "bam": (bam_note, 0.0)}
    voice = {s: snd_voice(s) for s in ("tu", "ki", "bam")}
    drone_regions = []

    bar = 0
    for _name, nbars, parts, synth in SECTIONS:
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
            if "shaker" in parts:           # bassi, leggermente umanizzati
                for s in range(16):
                    vel = 0.6 if s % 4 == 2 else (0.4 if s % 2 else 0.25)
                    jitter = rng.uniform(-0.003, 0.003)
                    mx.place(shakers[rng.integers(len(shakers))], at(s) + jitter, vel, pan=0.4)

            # il fraseggio
            if "phrase" in parts or "tuki" in parts or "bam_only" in parts:
                for s, name in phrase:
                    if name == "bam" and "tuki" in parts:
                        continue
                    if name != "bam" and "bam_only" in parts:
                        continue
                    x, pan = sounds[name]
                    verb = 0.3 if "big_verb" in parts else 0.05
                    gain = 0.55 if name == "bam" else 1.0   # bam piu' discreti (circa -5 dB)
                    if "bam_only" in parts:
                        gain *= 0.8
                    mx.place(x, at(s), gain, pan=pan, send=verb)

            # la voce dice "tu-ki tu-ki bam bam" sopra la battuta A:
            # "voice" = a ogni giro (breakdown), "voice8" = una volta ogni 8 battute, come richiamo
            if "voice" not in mute and bar % 2 == 0 and ("voice" in parts or ("voice8" in parts and bar % 8 == 0)):
                verb = 0.35 if "big_verb" in parts else 0.12
                for s, name in PHRASE_A:
                    mx.place(voice[name], at(s), 1.0, send=verb)

            # il synth: riff di 4 battute, filtro che si apre/chiude lungo la sezione
            if synth is not None and "synth" not in mute:
                shift, c0, c1, level = synth[:4]
                entry = len(synth) > 4 and synth[4] == "entry"
                for rb, pos, dur, deg, layer in RIFF:
                    if rb != bar % 4:
                        continue
                    gain = level
                    if entry and k < ENTRY_BARS:      # entrata graduale: prima le note portanti, poi le altre
                        if layer > 1 + k // 4:
                            continue
                        gain *= 0.35 + 0.65 * (k + pos / 16) / ENTRY_BARS
                    progress = (k + pos / 16) / nbars
                    cutoff = c0 * (c1 / c0) ** progress * 0.5    # interpolazione esponenziale, filtro piu' chiuso
                    x = snd_synth(degree_to_midi(deg + shift), dur * STEP * 0.85, cutoff)
                    mx.place(x, at(pos), gain, pan=0.0, send=0.08, delay=0.25)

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
            if "impact" in parts and k == 0:  # impatto all'ingresso della sezione
                crash = filt(noise(int(2 * SR)), "highpass", 3000) * decay(int(2 * SR), 0.5) * 0.35
                mx.place(crash, t0, 1.0, send=0.4)
            if "drone" in parts or "drone_low" in parts:
                drone_regions.append((t0, 0.3 if "drone" in parts else 0.15))
            bar += 1

    # drone: seghe scordate su Sol e La bemolle, la seconda minore lo rende cupo
    for t0, level in drone_regions:
        t = t_(BAR)
        x = sum(saw(f, t, rng.uniform()) for f in (49.0, 49.4, 73.4, 103.8, 104.3))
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

    # delay del synth: ottavo puntato, rimbalza tra sinistra e destra, sempre piu' scuro
    tap = int(3 * STEP * SR)
    echo = filt(mx.delay, "lowpass", 1800)
    for n in range(1, 5):
        shifted = np.zeros_like(echo)
        shifted[n * tap:] = echo[: len(echo) - n * tap] * 0.4 ** n
        side = 0 if n % 2 else 1
        mx.dry[side] += shifted * 0.8
        mx.dry[1 - side] += shifted * 0.2

    # riverbero stereo
    wet = np.stack([fftconvolve(mx.send, reverb_ir(1.8, s))[: len(mx.send)] for s in (2, 3)])
    out = mx.dry + 0.5 * wet
    if not master:
        return out, bars

    # master: taglio sotto 25 Hz, saturazione morbida, normalizzazione a -1 dBFS
    out = filt(out, "highpass", 25)
    out /= np.percentile(np.abs(out), 99.9)   # margine: solo i picchi piu' rari vengono saturati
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
    ap.add_argument("--mute", default="", help="parti da silenziare, es. synth,voice (per i confronti)")
    ap.add_argument("--out", default="industrial", help="nome del file in renders/")
    args = ap.parse_args()

    path = Path(__file__).resolve().parent.parent / "renders" / f"{args.out}.wav"
    path.parent.mkdir(exist_ok=True)
    out, bars = render(mute=tuple(m for m in args.mute.split(",") if m))
    write_wav(path, out)
    print(f"Scritto {path.name}: {bars} battute, {BPM} BPM, {out.shape[1] / SR:.0f} s")
    if args.play:
        subprocess.run(["pw-play", str(path)], check=True)


if __name__ == "__main__":
    main()
