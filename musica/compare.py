"""Confronto tra due mix della stessa canzone (es. export di Ardour contro render), sezione per sezione.

Misura il livello efficace (RMS) totale e in quattro bande (sulla somma dei due canali), e il canale sinistro e il
destro separati: cosi' anche un pan sbagliato si vede. Se il passaggio in DAW e' fedele, le differenze stanno entro
qualche decimo di dB: gli stessi plugin suonano le stesse note.
"""
import numpy as np
from scipy.signal import butter, sosfilt

from .render import read_wav

BANDS = {"sub <100": (None, 100), "bassi 150-400": (150, 400), "medi 600-3k": (600, 3000), "acuti 2-6k": (2000, 6000)}


def _db(x):
    return 20 * np.log10(np.sqrt(np.mean(x ** 2)) + 1e-12)


def _band(x, lo, hi, sr):
    sos = (butter(4, hi, "lowpass", fs=sr, output="sos") if lo is None
           else butter(4, [lo, hi], "bandpass", fs=sr, output="sos"))
    return sosfilt(sos, x)


def levels(path, song):
    x, sr = read_wav(path)
    x = x.mean(axis=1)
    bands = {k: _band(x, lo, hi, sr) for k, (lo, hi) in BANDS.items()}
    rows = []
    for name, start, bars in song.sections:
        sl = slice(int(song.seconds(song.at(start)) * sr), int(song.seconds(song.at(start + bars)) * sr))
        rows.append([_db(x[sl])] + [_db(b[sl]) for b in bands.values()])
    return np.array(rows), x, sr


def channels(path, song):
    """Livello del canale sinistro e del destro, sezione per sezione: [[sinistra, destra], ...]."""
    x, sr = read_wav(path)
    rows = []
    for name, start, bars in song.sections:
        sl = slice(int(song.seconds(song.at(start)) * sr), int(song.seconds(song.at(start + bars)) * sr))
        rows.append([_db(x[sl, 0]), _db(x[sl, 1])])
    return np.array(rows)


def section_table(song, stems, mix_path, log=print):
    """Livello (RMS, dBFS) di ogni traccia e del mix, sezione per sezione: da guardare prima di ascoltare."""
    mix, sr = read_wav(mix_path)
    cols = {name: x.mean(axis=1) for name, x in stems.items()}
    cols["mix"] = mix.mean(axis=1)
    log(f"\n{'sezione':14s}" + "".join(f"{c:>10s}" for c in cols))
    for name, start, bars in song.sections:
        sl = slice(int(song.seconds(song.at(start)) * sr), int(song.seconds(song.at(start + bars)) * sr))
        log(f"{name:14s}" + "".join(f"{max(-99.0, _db(x[sl])):10.1f}" for x in cols.values()))


def compare(a_path, b_path, song, title, log=print):
    """Stampa le differenze a - b per sezione e banda; restituisce lo scarto massimo in dB."""
    a, xa, sra = levels(a_path, song)
    b, xb, srb = levels(b_path, song)
    lr = channels(a_path, song) - channels(b_path, song)
    n = min(len(xa), len(xb))
    log(f"\n{title}  (dB, positivo = il primo piu' forte)")
    log(f"{'sezione':14s} {'totale':>8s} " + " ".join(f"{k:>14s}" for k in BANDS) + f" {'sinistra':>9s} {'destra':>7s}")
    worst = 0.0
    for (name, _s, _b), ra, rb, dlr in zip(song.sections, a, b, lr):
        d = np.concatenate([ra - rb, dlr])
        worst = max(worst, float(np.max(np.abs(d))))
        log(f"{name:14s} {d[0]:8.2f} " + " ".join(f"{v:14.2f}" for v in d[1:5]) + f" {d[5]:9.2f} {d[6]:7.2f}")
    if sra == srb:
        resid = _db(xa[:n] - xb[:n]) - _db(xb[:n])
        log(f"differenza tra le forme d'onda: {resid:.1f} dB sotto il segnale")
    log(f"scarto massimo: {worst:.2f} dB")
    return worst
