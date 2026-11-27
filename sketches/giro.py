# /// script
# requires-python = ">=3.11"
# dependencies = ["mido>=1.3"]
# ///
"""Genera un giro di 8 battute (La minore, Am-F-C-G x2) in MIDI e lo renderizza in WAV.

Uso:  uv run sketches/giro.py            -> renders/giro.mid + giro.wav
      uv run sketches/giro.py --bpm 90   -> tempo diverso
"""
import argparse
import subprocess
from pathlib import Path

import mido

TPB = 480                      # tick per semiminima
BAR = TPB * 4                  # 4/4
SOUNDFONT = "/usr/share/soundfonts/FluidR3_GM.sf2"

# Accordi: nome -> (fondamentale del basso, note dell'accordo)
CHORDS = {
    "Am": (45, [57, 60, 64]),  # A2 | A3 C4 E4
    "F":  (41, [57, 60, 65]),  # F2 | A3 C4 F4
    "C":  (48, [55, 60, 64]),  # C3 | G3 C4 E4
    "G":  (43, [55, 59, 62]),  # G2 | G3 B3 D4
}
PROGRESSION = ["Am", "F", "C", "G"] * 2

# Melodia: (battuta, posizione in ottavi, durata in ottavi, nota)
MELODY = [
    # prima frase
    (0, 0, 2, 76), (0, 2, 2, 72), (0, 4, 3, 69), (0, 7, 1, 71),
    (1, 0, 3, 72), (1, 3, 1, 69), (1, 4, 4, 65),
    (2, 0, 2, 67), (2, 2, 2, 72), (2, 4, 3, 76), (2, 7, 1, 74),
    (3, 0, 6, 74), (3, 6, 2, 71),
    # risposta, che sale e chiude sulla tonica
    (4, 0, 2, 76), (4, 2, 2, 79), (4, 4, 3, 81), (4, 7, 1, 79),
    (5, 0, 3, 77), (5, 3, 1, 76), (5, 4, 4, 72),
    (6, 0, 2, 72), (6, 2, 2, 74), (6, 4, 4, 76),
    (7, 0, 2, 74), (7, 2, 2, 71), (7, 4, 4, 69),
]

E8 = TPB // 2  # un ottavo


def to_track(name, events, channel, program=None):
    """events: lista di (tick_assoluto, 'on'/'off', nota, velocity)."""
    track = mido.MidiTrack()
    track.append(mido.MetaMessage("track_name", name=name, time=0))
    if program is not None:
        track.append(mido.Message("program_change", program=program, channel=channel, time=0))
    # gli 'off' prima degli 'on' allo stesso tick, per non troncare note ripetute
    events.sort(key=lambda e: (e[0], e[1] == "on"))
    last = 0
    for tick, kind, note, vel in events:
        msg = "note_on" if kind == "on" else "note_off"
        track.append(mido.Message(msg, note=note, velocity=vel, channel=channel, time=tick - last))
        last = tick
    return track


def note(events, start, length, pitch, vel):
    events.append((start, "on", pitch, vel))
    events.append((start + length, "off", pitch, 0))


def build(bpm):
    mid = mido.MidiFile(type=1, ticks_per_beat=TPB)

    meta = mido.MidiTrack()
    meta.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(bpm), time=0))
    meta.append(mido.MetaMessage("time_signature", numerator=4, denominator=4, time=0))
    meta.append(mido.MetaMessage("end_of_track", time=BAR * len(PROGRESSION)))
    mid.tracks.append(meta)

    drums, bass, keys, lead = [], [], [], []
    for bar, chord in enumerate(PROGRESSION):
        t0 = bar * BAR
        root, triad = CHORDS[chord]

        # Batteria: cassa su 1, 3 e "e" del 3; rullante su 2 e 4; charleston in ottavi
        for pos in (0, 4, 5):
            note(drums, t0 + pos * E8, E8, 36, 110)
        for pos in (2, 6):
            note(drums, t0 + pos * E8, E8, 38, 100)
        for pos in range(8):
            note(drums, t0 + pos * E8, E8, 42, 80 if pos % 2 else 95)
        if bar == len(PROGRESSION) - 1:  # piatto di chiusura per tornare al loop
            note(drums, t0 + 7 * E8, E8, 49, 90)

        # Basso: ottavi sulla fondamentale, con ottava e quinta per muoversi
        pattern = [0, 0, 12, 0, 0, 7, 12, 7]
        for pos, interval in enumerate(pattern):
            note(bass, t0 + pos * E8, E8 - 30, root + interval, 100 if pos % 2 == 0 else 85)

        # Piano elettrico: accordo sui tempi 1 e 3, mezza battuta ciascuno
        for half in (0, 2 * TPB):
            for p in triad:
                note(keys, t0 + half, 2 * TPB - 40, p, 70)

    for bar, pos, length, pitch in MELODY:
        note(lead, bar * BAR + pos * E8, length * E8 - 20, pitch, 90)

    mid.tracks.append(to_track("Batteria", drums, channel=9))
    mid.tracks.append(to_track("Basso", bass, channel=0, program=33))      # Electric Bass (finger)
    mid.tracks.append(to_track("Piano el.", keys, channel=1, program=4))   # Electric Piano 1
    mid.tracks.append(to_track("Melodia", lead, channel=2, program=11))    # Vibraphone
    return mid


def trim_to_loop(wav_path, seconds):
    """FluidSynth aggiunge secondi di silenzio in coda: taglia alla durata esatta del giro."""
    import wave
    with wave.open(str(wav_path), "rb") as w:
        params = w.getparams()
        frames = w.readframes(int(seconds * params.framerate))
    with wave.open(str(wav_path), "wb") as w:
        w.setparams(params)
        w.writeframes(frames)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bpm", type=int, default=100)
    ap.add_argument("--out", default="giro")
    ap.add_argument("--play", action="store_true", help="ascolta subito il risultato")
    ap.add_argument("--loop", type=int, default=1, help="quante volte ripeterlo con --play")
    args = ap.parse_args()

    here = Path(__file__).resolve().parent.parent / "renders"
    here.mkdir(exist_ok=True)
    mid_path, wav_path = here / f"{args.out}.mid", here / f"{args.out}.wav"
    build(args.bpm).save(mid_path)
    subprocess.run(
        ["fluidsynth", "-ni", "-q", "-g", "0.7", "-r", "44100", "-F", str(wav_path), SOUNDFONT, str(mid_path)],
        check=True,
    )
    trim_to_loop(wav_path, seconds=len(PROGRESSION) * 4 * 60 / args.bpm)
    print(f"Scritti {mid_path.name} e {wav_path.name} ({args.bpm} BPM, {len(PROGRESSION)} battute)")
    if args.play:
        for _ in range(args.loop):
            subprocess.run(["pw-play", str(wav_path)], check=True)


if __name__ == "__main__":
    main()
