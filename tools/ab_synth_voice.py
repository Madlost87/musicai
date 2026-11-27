# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Confronto A/B di synth, voce, effetti e master: plugin Faust contro sketches/industrial.py.

1. Synth: alcune note a cutoff diversi (faust/test_synth_notes.dsp) contro snd_synth().
2. Voce: tu, ki, bam (faust/test_voice_notes.dsp) contro snd_voice().
   Per ogni nota: picco, RMS, tempo per scendere di 20 dB, centroide (brillantezza), come tools/ab_kit.py.
3. Effetti (industrial_fx): 16 battute di riff del synth nelle due catene, riverbero e delay misurati a parte.
   Da qui il ritorno del riverbero per synth e voce.
4. Master: dal mix dello sketch prima del master ricava i default di industrial_master
   (le tracce in DAW escono a -16 dB rispetto allo sketch, il volume d'uscita di default dei plugin fx).

Ascolto: renders/ab_synth_voice_plugin.wav e renders/ab_synth_voice_sketch.wav.
Uso:  uv run tools/ab_synth_voice.py
"""
import importlib.util
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SR = 44100
FX_OUT_DB = -16.0    # volume d'uscita di default di industrial_kit_fx e industrial_fx
# (nota, cutoff Hz, durata s) — deve combaciare con faust/test_synth_notes.dsp
SYNTH_SLOTS = [(55, 200, 0.0981), (55, 800, 0.0981), (55, 2250, 0.0981), (58, 1000, 0.2942), (51, 400, 0.2942),
               (60, 3000, 0.0981)]
VOICE_SLOTS = ["tu", "ki", "bam"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


ab = load("ab_kit", ROOT / "tools" / "ab_kit.py")    # read_wav, write_wav, metrics


def run_faust(dsp, args, extra=()):
    tmp = Path(tempfile.mkdtemp())
    for f in (dsp, "industrial.lib", *extra):
        shutil.copy(ROOT / "faust" / f, tmp)
    subprocess.run(["faust2sndfile", dsp], cwd=tmp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([str(tmp / Path(dsp).stem)] + [str(a) for a in args], cwd=tmp, check=True, stdout=subprocess.DEVNULL)
    return tmp


def render_dsp(dsp, seconds, extra=()):
    tmp = run_faust(dsp, ["-sr", SR, "-s", int(seconds * SR), "out.wav"], extra)
    x = ab.read_wav(tmp / "out.wav")
    return x


def compare(title, names, plug, sketch, seconds):
    print(f"\n{title}")
    print(f"{'':16s} {'picco dB':>18s} {'RMS dB':>18s} {'-20 dB in s':>18s} {'centroide Hz':>20s}")
    print(f"{'':16s} {'plug  sketch':>18s} {'plug  sketch':>18s} {'plug  sketch':>18s} {'plug   sketch':>20s}")
    for i, name in enumerate(names):
        sl = slice(int(i * seconds * SR), int((i + 1) * seconds * SR))
        a, b = ab.metrics(plug[sl]), ab.metrics(sketch[sl])
        flag = "  <-- controlla" if abs(a[0] - b[0]) > 2 or abs(a[1] - b[1]) > 1.5 else ""
        print(f"{name:16s} {a[0]:8.1f} {b[0]:8.1f}  {a[1]:8.1f} {b[1]:8.1f}  {a[2]:8.3f} {b[2]:8.3f}  "
              f"{a[3]:9.0f} {b[3]:9.0f}{flag}")


def synth_test(sk):
    n = len(SYNTH_SLOTS)
    x = render_dsp("test_synth_notes.dsp", n)
    plug = x[:, 0] + x[:, 1]
    sketch = np.zeros(n * SR)
    for i, (midi, cut, dur) in enumerate(SYNTH_SLOTS):
        y = sk.snd_synth(midi, dur, cut) * 2 * np.sqrt(0.5)       # L+R con pan al centro
        sketch[i * SR: i * SR + len(y)] += y
    # le mandate devono essere 0.08 e 0.25 del segnale asciutto (L = R = dry * sqrt(1/2))
    dry = x[:, 0] / np.sqrt(0.5)
    ok = np.allclose(x[:, 2], dry * 0.08, atol=2e-4) and np.allclose(x[:, 3], dry * 0.25, atol=2e-4)
    names = [f"nota {m} @{c} Hz" for m, c, _ in SYNTH_SLOTS]
    compare("Synth, note singole (somma L+R, senza effetti)", names, plug, sketch, 1.0)
    print(f"  mandate riverbero 0.08 / delay 0.25: {'ok' if ok else 'DIVERSE dallo sketch'}")
    return plug, sketch


def voice_test(sk):
    x = render_dsp("test_voice_notes.dsp", 3, extra=("industrial_voice_samples.lib",))
    plug = x[:, 0] + x[:, 1]
    sketch = np.zeros(3 * SR)
    for i, syl in enumerate(VOICE_SLOTS):
        y = sk.snd_voice(syl) * 2 * np.sqrt(0.5)
        sketch[i * SR: i * SR + len(y)] += y
    compare("Voce, sillabe (somma L+R, note da 0.1 s: il campione deve suonare tutto)", VOICE_SLOTS, plug, sketch, 1.0)
    corr = [np.corrcoef(plug[i * SR:(i + 1) * SR], sketch[i * SR:(i + 1) * SR])[0, 1] for i in range(3)]
    print("  somiglianza della forma d'onda (1 = identica): " + ", ".join(f"{s} {c:.3f}" for s, c in zip(VOICE_SLOTS, corr)))
    return plug, sketch


def fx_test(sk):
    """16 battute di riff (cutoff 1000 Hz) nelle due catene di effetti."""
    from scipy.signal import fftconvolve
    bars = 16
    n = int((bars * sk.BAR + 3) * SR)
    bus = np.zeros(n)
    for b in range(bars):
        for rb, pos, dur, deg, _layer in sk.RIFF:
            if rb != b % 4:
                continue
            x = sk.snd_synth(sk.degree_to_midi(deg), dur * sk.STEP * 0.85, 1000)
            i = int((b * sk.BAR + pos * sk.STEP) * SR)
            bus[i:i + len(x)] += x[: n - i]
    send, dly = bus * 0.08, bus * 0.25

    tmp = Path(tempfile.mkdtemp())
    with wave.open(str(tmp / "in.wav"), "wb") as w:
        w.setnchannels(4)
        w.setsampwidth(2)
        w.setframerate(SR)
        inp = np.stack([np.zeros(n), np.zeros(n), send, dly], axis=1)
        w.writeframes((np.clip(inp, -1, 1) * 32767).astype("<i2").tobytes())
    run_faust("test_busfx.dsp", [tmp / "in.wav", tmp / "out.wav"])
    out = ab.read_wav(tmp / "out.wav")
    wet_p, echo_p = out[:, :2], out[:, 2:4]

    wet_s = np.stack([fftconvolve(send, sk.reverb_ir(1.8, s))[:n] for s in (2, 3)], axis=1) * 0.5
    tap = int(3 * sk.STEP * SR)
    e = sk.filt(dly, "lowpass", 1800)
    echo_s = np.zeros((n, 2))
    for k in range(1, 5):
        sh = np.zeros(n)
        sh[k * tap:] = e[: n - k * tap] * 0.4 ** k
        side = 0 if k % 2 else 1
        echo_s[:, side] += sh * 0.8
        echo_s[:, 1 - side] += sh * 0.2
    rms = lambda x: np.sqrt(np.mean(x ** 2))  # noqa: E731
    db = lambda r: 20 * np.log10(r)           # noqa: E731
    rev_return = rms(wet_s) / rms(wet_p)
    print("\nEffetti di synth e voce (industrial_fx), 16 battute di riff:")
    print(f"  delay: plugin contro sketch {db(rms(echo_p) / rms(echo_s)):+.2f} dB "
          f"(sinistra {db(rms(echo_p[:, 0]) / rms(echo_s[:, 0])):+.2f}, destra {db(rms(echo_p[:, 1]) / rms(echo_s[:, 1])):+.2f})")
    print(f"  riverbero: ritorno che pareggia lo sketch {rev_return:.2f} (default di industrial_fx: 1.98)")
    return rev_return


def master_calibration(sk):
    """Default di industrial_master: in DAW il mix arriva al master a FX_OUT_DB rispetto allo sketch."""
    pre, _ = sk.render(master=False)
    x = sk.filt(pre, "highpass", 25)
    p = np.percentile(np.abs(x), 99.9)
    y = np.tanh(1.2 * x / p)
    k = 10 ** (-1 / 20) / np.max(np.abs(y))
    in_db = -20 * np.log10(p) - FX_OUT_DB
    print("\nMaster (industrial_master), dal mix dello sketch prima del master:")
    print(f"  input gain {in_db:.1f} dB   (lo sketch divide per il 99.9 percentile = {p:.3f}, e le tracce arrivano a {FX_OUT_DB:.0f} dB)")
    print(f"  output     {20 * np.log10(k):.1f} dB   (dopo tanh(1.2 x) lo sketch porta il picco a -1 dBFS)")
    return in_db, 20 * np.log10(k)


def main():
    sk = load("industrial", ROOT / "sketches" / "industrial.py")
    sp, ss = synth_test(sk)
    vp, vs = voice_test(sk)
    (ROOT / "renders").mkdir(exist_ok=True)
    ab.write_wav(ROOT / "renders" / "ab_synth_voice_plugin.wav", np.concatenate([sp, vp]))
    ab.write_wav(ROOT / "renders" / "ab_synth_voice_sketch.wav", np.concatenate([ss, vs]))
    fx_test(sk)
    master_calibration(sk)


if __name__ == "__main__":
    main()
