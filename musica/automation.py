"""Automazioni di volume (il fader): il volume di una traccia nel tempo, la traccia che si abbassa a ogni colpo di
un'altra (la cassa che "schiaccia" il basso) e il fade-in / fade-out del pezzo intero (sul master).

Dalla partitura (Track.fader / fade / duck, Song.fade_in / fade_out) escono punti (campione, guadagno). Tra un punto
e l'altro il guadagno cambia in linea retta: il render lo applica con numpy, la sessione Ardour riceve gli stessi
punti come automazione del fader, con interpolazione lineare e stato Play (musica/ardour.py). Ardour di suo farebbe
una curva (a meta' tra 1 e 0.5 darebbe 0.72 invece di 0.75): forzata a lineare, render ed export coincidono.
Le rampe hanno un punto ogni sedicesimo, cosi' il volume cambia in modo regolare anche a orecchio (lineare in dB).
Il fader sta dopo strumento ed effetto (in Ardour i plugin sono prima del fader); quello del master dopo il
plugin master, come un fade fatto sul mix finito. Le automazioni non stanno nei file MIDI: sono del mixer.
"""
import numpy as np

from .score import SILENCE_DB, STEP

MAX_GAIN = 2.0          # +6 dB: il massimo del fader di Ardour
FADE_FLOOR_DB = -48.0   # da qui parte un fade-in, fin qui arriva un fade-out (poi silenzio)
ATTACK = 0.004          # secondi: la discesa a ogni colpo del duck, abbastanza lenta da non fare click
DUCK_SHAPE = [0.0, 0.25, 0.5, 1.0]          # istanti dopo il colpo, in frazioni del release...
DUCK_DEPTH = [1.0, 0.55, 0.25, 0.0]         # ...e quanto della discesa resta (risalita morbida)


def gain(db):
    """dB -> guadagno del fader (0 sotto SILENCE_DB; al massimo +6 dB, come il fader di Ardour)."""
    return 0.0 if db <= SILENCE_DB else min(MAX_GAIN, 10 ** (db / 20))


def _ramps(song, points):
    """Punti (tick, dB) -> (secondi, dB), con un punto ogni sedicesimo dove il volume cambia."""
    pts = sorted(points)
    out = []
    for (t0, d0), (t1, d1) in zip(pts, pts[1:]):
        out.append((t0, d0))
        n = int((t1 - t0) // STEP)
        if d0 != d1 and n > 1:
            out += [(t0 + (t1 - t0) * k / n, d0 + (d1 - d0) * k / n) for k in range(1, n)]
    out += pts[-1:]
    return [(song.seconds(t), d) for t, d in out]


def _hits(song, duck):
    src = next(t for t in song.tracks if t.name == duck.source)
    return np.array(sorted({song.seconds(n.tick) for n in src.notes if n.pitch == duck.pitch}))


def _duck_db(duck, hits, times):
    """dB del duck agli istanti `times`: a ogni colpo scende di duck.db e risale in duck.release secondi."""
    shape_t = np.array([-ATTACK] + [f * duck.release for f in DUCK_SHAPE])
    shape_v = np.array([0.0] + DUCK_DEPTH)
    out = np.zeros(len(times))
    for i, x in enumerate(times):
        lo = np.searchsorted(hits, x - duck.release, side="left")
        hi = np.searchsorted(hits, x + ATTACK, side="right")
        if lo < hi:
            out[i] = np.interp(x - hits[lo:hi], shape_t, shape_v).max() * duck.db
    return out


def curve(song, sr, points=(), ducks=()):
    """Punti (campione, guadagno) del fader, o None se il volume non cambia mai."""
    fader = _ramps(song, points) if points else []
    breaks = {0.0} | {t for t, _ in fader}
    hits = [_hits(song, d) for d in ducks]
    for d, h in zip(ducks, hits):
        breaks |= {x + dt for x in h for dt in [-ATTACK] + [f * d.release for f in DUCK_SHAPE]}
    times = np.array(sorted(t for t in breaks if t >= 0))
    db = np.interp(times, [t for t, _ in fader], [v for _, v in fader]) if fader else np.zeros(len(times))
    for d, h in zip(ducks, hits):
        if len(h):
            db += _duck_db(d, h, times)
    out = []
    for x, v in zip(times, db):
        s, g = int(round(x * sr)), gain(v)
        if out and out[-1][0] == s:
            out[-1] = (s, g)
        else:
            out.append((s, g))
    if all(g == 1.0 for _, g in out):
        return None
    # i punti in mezzo a un tratto piatto non servono
    return [p for i, p in enumerate(out)
            if i in (0, len(out) - 1) or not (out[i - 1][1] == p[1] == out[i + 1][1])]


def track_curve(song, track, sr):
    return curve(song, sr, track.fader_points, track.ducks) if (track.fader_points or track.ducks) else None


def master_curve(song, sr):
    """Fade del pezzo intero: dal pavimento a 0 dB (in), da 0 dB al pavimento e poi silenzio (out)."""
    pts = []
    if "in" in song.fades:
        pts += [(0, FADE_FLOOR_DB), (song.at(song.fades["in"]), 0.0)]
    if "out" in song.fades:
        end = song.end_tick
        pts += [(end - song.at(song.fades["out"]), 0.0), (end, FADE_FLOOR_DB), (end + STEP, SILENCE_DB)]
    return curve(song, sr, pts) if pts else None


# ---------------------------------------------------------------- pan
# Sulle nostre tracce (2 canali verso il master stereo) Ardour sceglie il panner "Stereo Balance" (priorita' 25
# contro 20 di "Equal Power Stereo", letta dai moduli in /usr/lib/ardour9/panners), con o senza interfaccia.
# Misurato il 27/11: sinistra = min(1, 2(1 - a)), destra = min(1, 2a), nessun passaggio tra i canali
# (a = azimut 0..1, 0.5 = centro). In Ardour l'azimut si automatizza in linea retta come il fader.
def pan_curve(song, track, sr):
    """Punti (campione, azimut 0..1) del pan, o None se la traccia resta al centro."""
    if not track.pan_points:
        return None
    out = []
    for t, pos in sorted(track.pan_points, key=lambda p: p[0]):     # stabile: a parita' di tick vale l'ultimo
        s, az = int(round(song.seconds(t) * sr)), (pos + 1.0) / 2.0
        if out and out[-1][0] == s:
            out[-1] = (s, az)
        else:
            out.append((s, az))
    if out[0][0] > 0:
        out.insert(0, (0, out[0][1]))
    return None if all(az == 0.5 for _, az in out) else out


def balance_gains(az):
    """Guadagni sinistra e destra del bilanciamento di Ardour per l'azimut az (anche array, campione per campione)."""
    return np.minimum(1.0, 2.0 * (1.0 - az)), np.minimum(1.0, 2.0 * az)


# ---------------------------------------------------------------- manopole degli effetti
def effect_curve(song, track, effect, param, sr):
    """Punti (campione, valore) di una manopola di un effetto della traccia, in linea retta tra i punti."""
    out = []
    for t, v in sorted(track.effect_points.get((effect, param), []), key=lambda p: p[0]):
        s = int(round(song.seconds(t) * sr))
        if out and out[-1][0] == s:
            out[-1] = (s, v)
        else:
            out.append((s, v))
    if out and out[0][0] > 0:
        out.insert(0, (0, out[0][1]))
    return out or None


def envelope(points, n):
    """Il guadagno campione per campione (n campioni), interpolato in linea retta come in Ardour."""
    return np.interp(np.arange(n), [s for s, _ in points], [g for _, g in points])
