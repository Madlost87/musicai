# /// script
# requires-python = ">=3.11"
# dependencies = ["mido>=1.3", "numpy>=1.26", "scipy>=1.11"]
# ///
"""Esporta l'arrangiamento di sketches/industrial.py in MIDI per una DAW.

Uscite in midi/:
  industrial.mid           tutte le parti (multitraccia: Kit, Voce, Synth) + tempo 130
  industrial_kit.mid       solo il kit           (una traccia: comodo per Ableton)
  industrial_voce.mid      solo la voce
  industrial_synth.mid     solo il synth (note + CC74 filtro + CC7 volume traccia)
  automazioni.csv          i movimenti di sezione da ridisegnare a mano se servono

Regole (vedi docs/note-map.md):
  - velocity = guadagno usato nello sketch * 127  -> nel plugin/sampler: ampiezza = velocity / 127
  - CC91 sulle tracce Kit e Voce: 0 = riverbero normale, 127 = modo "breakdown" (mandate grandi)
  - CC74 sul synth: cutoff, scala logaritmica 100 Hz (0) .. 8000 Hz (127)
  - CC7  sul synth: volume della traccia, 127 all'inizio (l'entrata graduale sta nella velocity:
    metterla anche nel CC7 la applicherebbe due volte nel plugin)

ATTENZIONE: il loop qui sotto rispecchia render() di sketches/industrial.py.
Se cambi l'arrangiamento li', aggiorna anche questo file.

Uso:  uv run tools/export_midi.py
"""
import csv
import importlib.util
import math
from pathlib import Path

import mido
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
TPB = 480
STEP_T = TPB // 4                # un sedicesimo in tick
BAR_T = 16 * STEP_T

# ---------------------------------------------------------------- mappa note (fonte di verita')
# compatta in 36..51 = i 16 pad di un Drum Rack di Ableton (C1..D#2)
KIT = {
    "kick": 36, "tu": 37, "ki": 38, "bam": 39, "clank": 40, "impact": 41,
    "hat": 42, "shaker": 43, "riser": 45, "ohat": 46, "drone": 47, "bam_long": 51,
}
VOICE = {"tu": 48, "ki": 49, "bam": 50}
KIT_CH, VOICE_CH, SYNTH_CH = 9, 1, 0


def load_sketch():
    path = ROOT / "sketches" / "industrial.py"
    spec = importlib.util.spec_from_file_location("industrial", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def vel(gain):
    return max(1, min(127, round(gain * 127)))


def cutoff_to_cc(hz):
    return max(0, min(127, round(127 * math.log(hz / 100) / math.log(8000 / 100))))


class Part:
    def __init__(self, name, channel):
        self.name, self.channel, self.events = name, channel, []   # (tick, ordine, messaggio)

    def note(self, tick, length, pitch, gain):
        tick = max(0, int(tick))
        self.events.append((tick, 1, mido.Message("note_on", channel=self.channel, note=pitch, velocity=vel(gain))))
        self.events.append((tick + max(1, int(length)), 0,
                            mido.Message("note_off", channel=self.channel, note=pitch, velocity=0)))

    def cc(self, tick, control, value):
        self.events.append((max(0, int(tick)), 0, mido.Message("control_change", channel=self.channel,
                                                               control=control, value=int(value))))

    def track(self):
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage("track_name", name=self.name, time=0))
        last = 0
        for tick, _order, msg in sorted(self.events, key=lambda e: (e[0], e[1])):
            tr.append(msg.copy(time=tick - last))
            last = tick
        return tr


def tempo_track(bpm, total_ticks):
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    tr.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    tr.append(mido.MetaMessage("end_of_track", time=total_ticks))
    return tr


def build(sk):
    rng = np.random.default_rng(130)
    kit, voice, synth_part = Part("Kit", KIT_CH), Part("Voce", VOICE_CH), Part("Synth", SYNTH_CH)
    auto = []   # righe per automazioni.csv
    jitter_t = 0.003 / sk.STEP * STEP_T

    synth_part.cc(0, 7, 127)
    bar = 0
    for name, nbars, parts, synth in sk.SECTIONS:
        start = bar * BAR_T
        big = "big_verb" in parts
        kit.cc(start, 91, 127 if big else 0)
        voice.cc(start, 91, 127 if big else 0)
        auto.append((bar + 1, name, "Kit+Voce", "riverbero (CC91)", "breakdown" if big else "normale", ""))
        if synth is not None:
            shift, c0, c1, level = synth[:4]
            auto.append((bar + 1, name, "Synth", "cutoff Hz (inizio -> fine sezione)",
                         round(c0 * 0.5), round(c1 * 0.5)))
            if len(synth) > 4 and synth[4] == "entry":
                auto.append((bar + 1, name, "Synth", f"volume entrata ({sk.ENTRY_BARS} battute)", "35%", "100%"))

        for k in range(nbars):
            t0 = bar * BAR_T
            at = lambda s: t0 + s * STEP_T  # noqa: E731
            phrase = sk.PHRASE_A if bar % 2 == 0 else sk.PHRASE_B

            if "kick" in parts:
                for beat in range(4):
                    kit.note(at(beat * 4), STEP_T, KIT["kick"], 1.0)
            if "hat8" in parts:
                for s in (2, 6, 10, 14):
                    kit.note(at(s), STEP_T // 2, KIT["hat"], 0.9)
            if "hat16" in parts:
                for s in range(16):
                    kit.note(at(s), STEP_T // 2, KIT["hat"], 0.9 if s % 2 else 0.5)
            if "ohat" in parts:
                for s in (2, 6, 10, 14):
                    kit.note(at(s), STEP_T, KIT["ohat"], 0.7)
            if "clank" in parts:
                for s in (3, 7, 11, 13):
                    kit.note(at(s), STEP_T, KIT["clank"], 1.0)
            if "shaker" in parts:
                for s in range(16):
                    g = 0.6 if s % 4 == 2 else (0.4 if s % 2 else 0.25)
                    kit.note(at(s) + rng.uniform(-jitter_t, jitter_t), STEP_T // 2, KIT["shaker"], g)

            if "phrase" in parts or "tuki" in parts or "bam_only" in parts:
                for s, hit in phrase:
                    if hit == "bam" and "tuki" in parts:
                        continue
                    if hit != "bam" and "bam_only" in parts:
                        continue
                    g = 0.55 if hit == "bam" else 1.0
                    if "bam_only" in parts:
                        g *= 0.8
                    kit.note(at(s), STEP_T, KIT[hit], g)

            if bar % 2 == 0 and ("voice" in parts or ("voice8" in parts and bar % 8 == 0)):
                for s, syl in sk.PHRASE_A:
                    voice.note(at(s), STEP_T * (4 if syl == "bam" else 2), VOICE[syl], 1.0)

            if synth is not None:
                shift, c0, c1, level = synth[:4]
                entry = len(synth) > 4 and synth[4] == "entry"
                for rb, pos, dur, deg, layer in sk.RIFF:
                    if rb != bar % 4:
                        continue
                    g = level
                    if entry and k < sk.ENTRY_BARS:
                        if layer > 1 + k // 4:
                            continue
                        g *= 0.35 + 0.65 * (k + pos / 16) / sk.ENTRY_BARS
                    progress = (k + pos / 16) / nbars
                    cutoff = c0 * (c1 / c0) ** progress * 0.5
                    synth_part.cc(at(pos), 74, cutoff_to_cc(cutoff))
                    synth_part.note(at(pos), dur * STEP_T * 0.85, sk.degree_to_midi(deg + shift), g)

            if "ki_roll" in parts:
                step = 2 if k == 0 else 1
                for s in range(0, 16, step):
                    kit.note(at(s), STEP_T // 2, KIT["ki"], 0.3 + 0.7 * (k + s / 16) / 2)
            if "riser" in parts and k == 0:
                kit.note(t0, 2 * BAR_T, KIT["riser"], 0.8)
            if "last_bam" in parts and k == 0:
                kit.note(t0, 4 * STEP_T, KIT["bam_long"], 1.0)
                kit.note(at(3), STEP_T, KIT["ki"], 0.4)
            if "impact" in parts and k == 0:
                kit.note(t0, 8 * STEP_T, KIT["impact"], 1.0)
            if "drone" in parts or "drone_low" in parts:   # velocity = livello relativo (127 = drone pieno)
                kit.note(t0, BAR_T - 10, KIT["drone"], 1.0 if "drone" in parts else 0.5)
            bar += 1
    return kit, voice, synth_part, bar * BAR_T, auto


def main():
    sk = load_sketch()
    out = ROOT / "midi"
    out.mkdir(exist_ok=True)
    kit, voice, synth_part, total, auto = build(sk)

    full = mido.MidiFile(type=1, ticks_per_beat=TPB)
    full.tracks.append(tempo_track(sk.BPM, total))
    for p in (kit, voice, synth_part):
        full.tracks.append(p.track())
    full.save(out / "industrial.mid")

    for p, suffix in ((kit, "kit"), (voice, "voce"), (synth_part, "synth")):
        single = mido.MidiFile(type=1, ticks_per_beat=TPB)
        single.tracks.append(tempo_track(sk.BPM, total))
        single.tracks.append(p.track())
        single.save(out / f"industrial_{suffix}.mid")

    with open(out / "automazioni.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["battuta", "sezione", "traccia", "parametro", "da", "a"])
        w.writerows(auto)

    notes = {p.name: sum(1 for e in p.events if e[2].type == "note_on") for p in (kit, voice, synth_part)}
    print(f"MIDI scritti in midi/: {total // BAR_T} battute a {sk.BPM} BPM, note {notes}")


if __name__ == "__main__":
    main()
