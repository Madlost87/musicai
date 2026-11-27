"""Partitura -> audio, suonato dagli stessi plugin LV2 della DAW (build/lv2render), senza DAW.

Per ogni traccia: strumento (dalle note) -> effetto -> stereo. Somma delle tracce -> master.
Il master riceve il guadagno calcolato sulla canzone come fa lo sketch di industrial (divide per il 99.9
percentile, tanh(1.2 x), picco a -1 dBFS): gli stessi valori vanno nel plugin master della sessione Ardour.
Uscite in renders/<canzone>/: mix.wav (da ascoltare), traccia_<nome>.wav (le singole tracce).
"""
import math
import tempfile
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from . import automation
from . import midi as smidi
from .instruments import (EFFECTS, MASTER, audio_ports, effect_param_name, effect_params, install_presets, lv2render,
                          params_for, plugins_for, preset_file)

SR = 48000
PRE = 4096       # campioni di silenzio prima delle note: al primo blocco i plugin Faust azzerano le voci,
                 # e ACE Fluid Synth carica i campioni
TAIL = 4.0       # secondi dopo l'ultima nota: code di riverbero e rumble


def frames_for(song):
    return int(math.ceil((song.length_seconds + TAIL) * SR))


def sample_events(song, track, offset=0):
    """Eventi MIDI della traccia in campioni a SR: (campione, status, dato1, dato2), in ordine. Il cambio di
    programma ha un dato solo: (campione, status, dato1)."""
    out = []
    for tick, _order, msg in smidi.track_events(track, song):
        out.append((offset + round(song.seconds(tick) * SR), *msg.bytes()))
    return out


def write_wav(path, x, sr=SR):
    """x: (campioni, canali) float -> WAV 16 bit."""
    pcm = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        sr, ch = w.getframerate(), w.getnchannels()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, ch) / 32767
    return x, sr


def render_track(song, track, tmp):
    inst, fx = plugins_for(song, track)
    params = params_for(song, track)
    frames = PRE + frames_for(song)
    ev = tmp / f"{track.name}.txt"
    ev.write_text("\n".join(" ".join(map(str, e)) for e in sample_events(song, track, PRE)) + "\n")
    last = tmp / f"{track.name}_inst.f32"
    lv2render(inst, SR, frames, last, midi=ev, params=params["plugin"], preset=preset_file(track.instrument))
    if fx:
        lv2render(fx, SR, frames, tmp / f"{track.name}_fx.f32", inp=last, params=params["fx"])
        last = tmp / f"{track.name}_fx.f32"
    for k, (name, eparams) in enumerate(track.effects):
        last = apply_effect(song, track, k, name, eparams, last, frames, tmp)
    outs = np.fromfile(last, dtype="<f4").reshape(-1, 2)
    return outs[PRE:].astype(np.float64)


def apply_effect(song, track, k, name, eparams, src, frames, tmp):
    """Un effetto del catalogo (instruments.EFFECTS) sul suono stereo della traccia, con le sue automazioni.
    Plugin mono: una copia per canale, come fa Ardour. Ingressi in piu' (sidechain): silenzio."""
    plugin = EFFECTS[name]["plugin"]
    n_in, n_out = audio_ports(plugin)
    params = effect_params(song, name, eparams)
    autos = {}
    for (ename, pname) in track.effect_points:
        if ename == name:
            path = tmp / f"{track.name}_fx{k}_auto{len(autos)}.txt"
            curve = automation.effect_curve(song, track, ename, pname, SR)
            path.write_text("\n".join(f"{s + PRE} {v!r}" for s, v in curve) + "\n")   # l'ingresso comincia con PRE
            autos[effect_param_name(name, pname)] = path
    out = tmp / f"{track.name}_fx{k}.f32"
    if n_in == 1 and n_out == 1:
        x = np.fromfile(src, dtype="<f4").reshape(-1, 2)
        y = np.empty_like(x)
        for c in (0, 1):
            ci, co = tmp / f"{track.name}_fx{k}_in{c}.f32", tmp / f"{track.name}_fx{k}_out{c}.f32"
            np.ascontiguousarray(x[:, c]).tofile(ci)
            lv2render(plugin, SR, frames, co, inp=ci, params=params, autos=autos)
            y[:, c] = np.fromfile(co, dtype="<f4")
        y.tofile(out)
    else:
        lv2render(plugin, SR, frames, out, inp=src, params=params, autos=autos, in_ch=2 if n_in != 2 else None)
    return out


def master_settings(premaster):
    """Guadagni del master per questa canzone (stessa logica dello sketch di industrial)."""
    x = sosfilt(butter(2, 25, "highpass", fs=SR, output="sos"), premaster, axis=0)
    p = np.percentile(np.abs(x), 99.9)
    y = np.tanh(1.2 * x / p)
    return {"input gain dB": round(-20 * math.log10(p), 2),
            "output dB": round(20 * math.log10(10 ** (-1 / 20) / np.max(np.abs(y))), 2)}


def render(song, outdir, log=print):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    install_presets()
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        with ThreadPoolExecutor(max_workers=len(song.tracks)) as pool:
            stems = dict(zip([tr.name for tr in song.tracks],
                             pool.map(lambda tr: render_track(song, tr, tmp), song.tracks)))
        for tr in song.tracks:                   # fader e pan delle tracce (dopo strumento ed effetto, come in Ardour)
            c = automation.track_curve(song, tr, SR)
            if c:
                stems[tr.name] = stems[tr.name] * automation.envelope(c, len(stems[tr.name]))[:, None]
            p = automation.pan_curve(song, tr, SR)
            if p:
                left, right = automation.balance_gains(automation.envelope(p, len(stems[tr.name])))
                stems[tr.name] = stems[tr.name] * np.stack([left, right], axis=1)
        for name, x in stems.items():
            write_wav(outdir / f"traccia_{name.lower()}.wav", x)
        premaster = sum(stems.values())
        settings = master_settings(premaster)
        premaster.astype("<f4").tofile(tmp / "premaster.f32")
        lv2render(MASTER, SR, len(premaster), tmp / "mix.f32", inp=tmp / "premaster.f32", params=settings)
        mix = np.fromfile(tmp / "mix.f32", dtype="<f4").reshape(-1, 2).astype(np.float64)
    mc = automation.master_curve(song, SR)       # fade del pezzo: fader del master, dopo il plugin master
    if mc:
        mix = mix * automation.envelope(mc, len(mix))[:, None]
    write_wav(outdir / "mix.wav", mix)
    peak = 20 * math.log10(np.max(np.abs(mix)) + 1e-12)
    log(f"  render: {outdir / 'mix.wav'}  {len(mix) / SR:.1f} s, picco {peak:.1f} dBFS, "
        f"master: ingresso {settings['input gain dB']:+.1f} dB, uscita {settings['output dB']:+.1f} dB")
    return {"mix": outdir / "mix.wav", "master": settings, "stems": stems}
