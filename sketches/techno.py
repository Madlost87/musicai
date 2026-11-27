# /// script
# requires-python = ">=3.11"
# dependencies = ["mido>=1.3"]
# ///
"""Pezzo techno di 2 minuti con pianoforte: 64 battute a 128 BPM in La minore.

Uso:  uv run sketches/techno.py           -> renders/techno.mid + techno.wav
      uv run sketches/techno.py --play    -> genera e ascolta
"""
import argparse
import array
import subprocess
import wave
from pathlib import Path

import mido

TPB = 480
S16 = TPB // 4          # un sedicesimo
BAR = TPB * 4
BPM = 128
SOUNDFONT = "/usr/share/soundfonts/FluidR3_GM.sf2"

# Armonia: un accordo ogni 2 battute, ciclo di 8 battute
CHORDS = [  # (nome, fondamentale del basso, voicing del piano)
    ("Am7",   33, [57, 60, 64, 67]),
    ("Fmaj7", 29, [53, 57, 60, 64]),
    ("Dm7",   38, [53, 57, 60, 62]),
    ("Em7",   40, [55, 59, 62, 64]),
]

# Struttura: (nome, battute, parti attive)
SECTIONS = [
    ("intro",       8, {"kick", "hat"}),
    ("groove",      8, {"kick", "hat", "clap", "bass"}),
    ("piano entra", 8, {"kick", "hat", "clap", "bass", "ohat", "stab"}),
    ("pieno",       8, {"kick", "hat", "clap", "bass", "ohat", "arp", "pad"}),
    ("breakdown",   8, {"pad", "chords", "melody", "roll"}),
    ("drop",        8, {"kick", "hat", "clap", "bass", "ohat", "arp", "stab", "crash"}),
    ("pieno 2",     8, {"kick", "hat", "clap", "bass", "ohat", "ride", "pad", "melody", "crash"}),
    ("outro",       8, {"kick", "hat", "stab", "fade"}),
]

# Melodia di pianoforte, 8 battute: (battuta, posizione in 16esimi, durata in 16esimi, nota)
MELODY = [
    (0, 0, 6, 76), (0, 6, 2, 74), (0, 8, 4, 72), (0, 12, 4, 76),
    (1, 0, 8, 81), (1, 8, 8, 79),
    (2, 0, 4, 81), (2, 4, 4, 79), (2, 8, 4, 77), (2, 12, 4, 76),
    (3, 0, 16, 72),
    (4, 0, 6, 74), (4, 6, 2, 77), (4, 8, 8, 81),
    (5, 0, 4, 79), (5, 4, 4, 77), (5, 8, 8, 76),
    (6, 0, 4, 71), (6, 4, 4, 74), (6, 8, 8, 76),
    (7, 0, 8, 79), (7, 8, 8, 83),
]

STAB_POS = [3, 6, 11, 14]                                  # accordi sincopati
ARP_PATTERN = [0, 2, 1, 3, 4, 3, 2, 1, 0, 2, 1, 3, 4, 3, 2, 4]
BASS_POS = [1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15]       # basso "rolling" tra le casse


class Part:
    def __init__(self, name, channel, program=None):
        self.name, self.channel, self.program = name, channel, program
        self.events = []

    def note(self, start, length, pitch, vel):
        vel = max(1, min(127, int(vel)))
        self.events.append((start, 1, pitch, vel))
        self.events.append((start + length, 0, pitch, 0))

    def track(self):
        tr = mido.MidiTrack()
        tr.append(mido.MetaMessage("track_name", name=self.name, time=0))
        if self.program is not None:
            tr.append(mido.Message("program_change", program=self.program, channel=self.channel, time=0))
        last = 0
        for tick, is_on, pitch, vel in sorted(self.events):
            kind = "note_on" if is_on else "note_off"
            tr.append(mido.Message(kind, note=pitch, velocity=vel, channel=self.channel, time=tick - last))
            last = tick
        return tr


def build():
    drums = Part("Batteria", 9)
    bass = Part("Basso synth", 0, program=38)   # Synth Bass 1
    piano = Part("Pianoforte", 1, program=0)    # Acoustic Grand Piano
    pad = Part("Pad", 2, program=89)            # Warm Pad

    bar = 0
    for _name, length, parts in SECTIONS:
        for k in range(length):
            t0 = bar * BAR
            _chord, root, voicing = CHORDS[(bar // 2) % 4]
            level = 1 - k / length if "fade" in parts else 1.0   # dissolvenza nell'outro

            if "kick" in parts:
                for beat in range(4):
                    drums.note(t0 + beat * TPB, S16, 36, 120 * max(level, 0.5))
            if "clap" in parts:
                for beat in (1, 3):
                    drums.note(t0 + beat * TPB, S16, 39, 100)
            if "hat" in parts:
                for p in range(16):
                    drums.note(t0 + p * S16, S16 // 2, 42, (70 if p % 2 else 50) * level + 10)
            if "ohat" in parts:
                for p in (2, 6, 10, 14):
                    drums.note(t0 + p * S16, S16 * 2, 46, 85)
            if "ride" in parts:
                for beat in range(4):
                    drums.note(t0 + beat * TPB, TPB, 51, 70)
            if "crash" in parts and k == 0:
                drums.note(t0, TPB * 2, 49, 110)
            if "roll" in parts and k >= length - 2:   # rullata che sale verso il drop
                step = S16 * 2 if k == length - 2 else S16
                n = BAR // step
                for i in range(n):
                    progress = (k - (length - 2) + i / n) / 2
                    drums.note(t0 + i * step, step // 2, 38, 40 + 85 * progress)

            if "bass" in parts:
                for p in BASS_POS:
                    drums_free = p not in (0, 4, 8, 12)
                    if drums_free:
                        bass.note(t0 + p * S16, S16 - 20, root + (12 if p in (3, 11) else 0),
                                  95 if p % 4 == 2 else 75)

            if "stab" in parts:
                for p in STAB_POS:
                    for pitch in voicing:
                        piano.note(t0 + p * S16, 100, pitch, 85 * level + 10)
            if "arp" in parts:
                tones = voicing + [voicing[0] + 12]
                for p, idx in enumerate(ARP_PATTERN):
                    piano.note(t0 + p * S16, S16 - 10, tones[idx] + 12, 80 if p % 4 == 0 else 62)
            if "chords" in parts and bar % 2 == 0:   # accordi lunghi nel breakdown
                for pitch in voicing:
                    piano.note(t0, BAR * 2 - 60, pitch - 12, 55)
            if "pad" in parts and bar % 2 == 0:
                for pitch in voicing:
                    pad.note(t0, BAR * 2 - 30, pitch, 45)
            bar += 1

        if "melody" in parts:
            start_bar = bar - length
            for b, pos, dur, pitch in MELODY:
                piano.note((start_bar + b) * BAR + pos * S16, dur * S16 - 20, pitch, 92)

    mid = mido.MidiFile(type=1, ticks_per_beat=TPB)
    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(BPM), time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    meta.append(mido.MetaMessage("end_of_track", time=bar * BAR))
    mid.tracks.append(meta)
    for part in (drums, bass, piano, pad):
        mid.tracks.append(part.track())
    return mid, bar


def finish_wav(path, seconds, tail=1.5, peak_db=-1.0):
    """Taglia il silenzio in coda (lasciando la coda del riverbero) e normalizza a -1 dBFS."""
    with wave.open(str(path), "rb") as w:
        params = w.getparams()
        data = array.array("h", w.readframes(int((seconds + tail) * params.framerate)))
    peak = max(max(data), -min(data)) or 1
    gain = (32767 * 10 ** (peak_db / 20)) / peak
    data = array.array("h", (int(x * gain) for x in data))
    fade = int(tail * params.framerate) * params.nchannels   # dissolvenza sulla coda
    for i in range(fade):
        data[-fade + i] = int(data[-fade + i] * (1 - i / fade))
    with wave.open(str(path), "wb") as w:
        w.setparams(params)
        w.writeframes(data.tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--play", action="store_true", help="ascolta subito il risultato")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent.parent / "renders"
    here.mkdir(exist_ok=True)
    mid_path, wav_path = here / "techno.mid", here / "techno.wav"
    mid, bars = build()
    mid.save(mid_path)
    subprocess.run(
        ["fluidsynth", "-ni", "-q", "-g", "0.5", "-r", "44100", "-F", str(wav_path), SOUNDFONT, str(mid_path)],
        check=True, stderr=subprocess.DEVNULL,
    )
    seconds = bars * 4 * 60 / BPM
    finish_wav(wav_path, seconds)
    print(f"Scritti {mid_path.name} e {wav_path.name}: {bars} battute, {BPM} BPM, {seconds:.0f} s")
    if args.play:
        subprocess.run(["pw-play", str(wav_path)], check=True)


if __name__ == "__main__":
    main()
