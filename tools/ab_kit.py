# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy>=1.26", "scipy>=1.11"]
# ///
"""Confronto A/B dei colpi del kit: plugin Faust (faust/industrial.lib) contro sketch (sketches/industrial.py).

Compila faust/test_kit_oneshots.dsp con faust2sndfile, lo fa suonare, genera gli stessi colpi dallo sketch
e confronta colpo per colpo (somma L+R, senza riverbero):
  picco e RMS (dB), tempo per scendere di 20 dB, centroide spettrale (brillantezza).

Scrive anche renders/ab_kit_plugin.wav e renders/ab_kit_sketch.wav per ascoltarli.

Uso:  uv run tools/ab_kit.py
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
LENGTH = 24.0
# (nome, nota, inizio s) — deve combaciare con faust/test_kit_oneshots.dsp
SLOTS = [("kick", 36, 0.0), ("tu", 37, 1.5), ("ki", 38, 3.0), ("bam", 39, 4.5), ("clank", 40, 6.0),
         ("impact", 41, 7.5), ("hat", 42, 10.0), ("shaker", 43, 11.5), ("ohat", 46, 13.0),
         ("bam lungo", 51, 14.5), ("drone", 47, 16.5), ("riser", 45, 19.0)]
PAN = {"tu": -0.25, "ki": 0.3, "hat": 0.15, "shaker": 0.4, "ohat": -0.1}


def load_sketch():
    spec = importlib.util.spec_from_file_location("industrial", ROOT / "sketches" / "industrial.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def render_plugin():
    with tempfile.TemporaryDirectory() as tmp:
        for f in ("test_kit_oneshots.dsp", "industrial.lib"):
            shutil.copy(ROOT / "faust" / f, tmp)
        subprocess.run(["faust2sndfile", "test_kit_oneshots.dsp"], cwd=tmp, check=True,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        out = Path(tmp) / "out.wav"
        subprocess.run([str(Path(tmp) / "test_kit_oneshots"), "-sr", str(SR), "-s", str(int(LENGTH * SR)), str(out)],
                       check=True, stdout=subprocess.DEVNULL)
        x = read_wav(out)
    return x[:, 0] + x[:, 1]     # somma L+R delle uscite asciutte


def read_wav(path):
    with wave.open(str(path), "rb") as w:
        ch, width = w.getnchannels(), w.getsampwidth()
        raw = w.readframes(w.getnframes())
    if width == 2:
        data = np.frombuffer(raw, "<i2") / 32767
    elif width == 4:
        data = np.frombuffer(raw, "<i4") / 2147483647
    else:
        raise ValueError(f"campioni a {width * 8} bit non gestiti")
    return data.reshape(-1, ch)


def write_wav(path, x):
    pcm = (np.clip(x / max(1e-9, np.max(np.abs(x))) * 0.9, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def render_sketch(sk):
    out = np.zeros(int(LENGTH * SR))
    step = sk.STEP
    n_bam = int(sk.BAM_LENGTH * SR)
    gate = np.ones(n_bam)
    gate[-int(0.03 * SR):] = np.linspace(1, 0, int(0.03 * SR))
    bar = sk.BAR
    t = sk.t_(bar)
    drone = sum(sk.saw(f, t, 0.0) for f in (49.0, 49.4, 73.4, 103.8, 104.3))
    drone = sk.filt(drone, "lowpass", 450)
    drone = np.tanh(1.5 * drone / np.max(np.abs(drone))) * 0.3 * 0.35
    drone *= np.minimum(1, np.minimum(t / 0.05, (bar - t) / 0.05))
    n_r = int(2 * bar * SR)
    ramp = np.linspace(0, 1, n_r) ** 2
    riser = np.tanh(2 * (sk.osc(np.geomspace(150, 3000, n_r)) * 0.15
                         + sk.filt(sk.noise(n_r), "highpass", 1500) * 0.25)) * ramp
    impact = sk.filt(sk.noise(int(2 * SR)), "highpass", 3000) * sk.decay(int(2 * SR), 0.5) * 0.35
    sounds = {
        "kick": sk.snd_kick(), "tu": sk.snd_tu(), "ki": sk.snd_ki(), "bam": sk.snd_bam()[:n_bam] * gate,
        "clank": sk.snd_clank(), "impact": impact, "hat": sk.snd_hat(0.018), "shaker": sk.snd_shaker(),
        "ohat": sk.snd_hat(0.09), "bam lungo": sk.snd_bam(), "drone": drone, "riser": riser,
    }
    for name, _note, start in SLOTS:
        x = sounds[name]
        p = PAN.get(name, 0.0)
        x = x * (np.sqrt((1 - p) / 2) + np.sqrt((1 + p) / 2))   # come L+R del plugin
        i = int(start * SR)
        out[i:i + len(x)] += x[: len(out) - i]
    return out


def metrics(x):
    db = lambda v: 20 * np.log10(v + 1e-12)  # noqa: E731
    frame = int(0.005 * SR)
    env = np.sqrt(np.convolve(x ** 2, np.ones(frame) / frame, mode="same"))
    ipk = int(np.argmax(env))
    below = np.where(env[ipk:] < env[ipk] * 0.1)[0]
    t20 = below[0] / SR if len(below) else float("nan")
    spec = np.abs(np.fft.rfft(x))
    freqs = np.fft.rfftfreq(len(x), 1 / SR)
    centroid = np.sum(freqs * spec) / (np.sum(spec) + 1e-12)
    return db(np.max(np.abs(x))), db(np.sqrt(np.mean(x ** 2))), t20, centroid


def run_faust(dsp, args):
    """Compila un .dsp di test con faust2sndfile ed esegue il programma con gli argomenti dati."""
    tmp = Path(tempfile.mkdtemp())
    for f in (dsp, "industrial.lib"):
        shutil.copy(ROOT / "faust" / f, tmp)
    subprocess.run(["faust2sndfile", dsp], cwd=tmp, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    subprocess.run([str(tmp / Path(dsp).stem)] + [str(a) for a in args], check=True, stdout=subprocess.DEVNULL)
    return tmp


def fx_calibration(sk):
    """Stesso ingresso nella catena dello sketch e in quella del plugin: ricava i default dell'fx."""
    from scipy.signal import fftconvolve
    bars = 16
    n = int(bars * sk.BAR * SR)
    kick_bus, send, ktrig = np.zeros(n), np.zeros(n), np.zeros(n)
    kick = sk.snd_kick()
    hits = {"tu": sk.snd_tu(), "ki": sk.snd_ki(), "bam": sk.snd_bam()[: int(sk.BAM_LENGTH * SR)]}
    for b in range(bars):
        t0 = b * sk.BAR
        for beat in range(4):
            i = int((t0 + beat * 4 * sk.STEP) * SR)
            kick_bus[i:i + len(kick)] += kick[: n - i]
            ktrig[i] = 1.0
        for s, name in (sk.PHRASE_A if b % 2 == 0 else sk.PHRASE_B):
            i = int((t0 + s * sk.STEP) * SR)
            x = hits[name] * (0.55 if name == "bam" else 1.0) * 0.05
            send[i:i + len(x)] += x[: n - i]

    # ingresso a 5 canali per il plugin (L e R a zero: misuriamo solo gli effetti)
    inp = np.stack([np.zeros(n), np.zeros(n), send, kick_bus, ktrig], axis=1)
    tmp = Path(tempfile.mkdtemp())
    with wave.open(str(tmp / "in.wav"), "wb") as w:
        w.setnchannels(5)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(inp, -1, 1) * 32767).astype("<i2").tobytes())
    run_faust("test_fx_calib.dsp", [tmp / "in.wav", tmp / "out.wav"])
    out = read_wav(tmp / "out.wav")
    wet_p, rum_p = out[:, :2], out[:, 2] * 100     # il test esce /100 per non saturare il file a 16 bit

    # catena dello sketch
    wet_s = np.stack([fftconvolve(send, sk.reverb_ir(1.8, s))[:n] for s in (2, 3)], axis=1) * 0.5
    rum_s = sk.filt(fftconvolve(kick_bus, sk.reverb_ir(2.5, 1))[:n], "lowpass", 140, order=4)
    steady = slice(n // 2, n)                       # seconda meta': coda del rumble a regime
    rum_max = np.max(np.abs(rum_s[steady]))         # lo sketch normalizza sul massimo del pezzo
    rms = lambda x: np.sqrt(np.mean(x ** 2))        # noqa: E731

    rev_return = rms(wet_s[steady]) / rms(wet_p[steady])
    rum_drive = 1.5 / rum_max * rms(rum_s[steady]) / rms(rum_p[steady])
    print("\nTaratura dell'fx (stesso ingresso nelle due catene):")
    print(f"  reverb return  -> {rev_return:.2f}   (ritorno che da' al plugin lo stesso livello di riverbero dello sketch)")
    print(f"  rumble drive   -> {rum_drive:.2f}   (lo sketch satura tanh(1.5 * rumble / massimo))")
    return rev_return, rum_drive


def main():
    sk = load_sketch()
    plug = render_plugin()
    sketch = render_sketch(sk)
    (ROOT / "renders").mkdir(exist_ok=True)
    write_wav(ROOT / "renders" / "ab_kit_plugin.wav", plug)
    write_wav(ROOT / "renders" / "ab_kit_sketch.wav", sketch)

    print(f"{'colpo':10s} {'picco dB':>18s} {'RMS dB':>18s} {'-20 dB in s':>18s} {'centroide Hz':>20s}")
    print(f"{'':10s} {'plug  sketch':>18s} {'plug  sketch':>18s} {'plug  sketch':>18s} {'plug   sketch':>20s}")
    starts = [s for _, _, s in SLOTS] + [LENGTH]
    for (name, _note, start), end in zip(SLOTS, starts[1:]):
        sl = slice(int(start * SR), int(end * SR))
        a, b = metrics(plug[sl]), metrics(sketch[sl])
        flag = "  <-- controlla" if abs(a[0] - b[0]) > 2 or abs(a[1] - b[1]) > 2 else ""
        print(f"{name:10s} {a[0]:8.1f} {b[0]:8.1f}  {a[1]:8.1f} {b[1]:8.1f}  {a[2]:8.3f} {b[2]:8.3f}  "
              f"{a[3]:9.0f} {b[3]:9.0f}{flag}")
    fx_calibration(sk)


if __name__ == "__main__":
    main()
