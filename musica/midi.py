"""Partitura -> file MIDI: uno multitraccia (<nome>.mid) e uno per traccia (<nome>_<traccia>.mid).

Regole (docs/note-map.md): velocity = volume * 127, kit sul canale 10, sezioni come marcatori MIDI.
"""
from pathlib import Path

import mido

from .score import PPQ


def vel(v):
    return max(1, min(127, round(v * 127)))


def program_events(track, song=None):
    """gm e gm_drums: (tick, programma). Quelli scritti e, a ogni sezione, di nuovo quello in corso: ACE Fluid Synth
    non salva il programma nel suo stato, cosi' partendo da un marcatore in Ardour suona il suono giusto."""
    if not track.programs:
        return []
    marks = sorted(track.programs, key=lambda m: m[0])         # stabile: a parita' di tick vale l'ultimo scritto
    ticks = {t for t, _ in marks} | ({int(song.at(start)) for _, start, _ in song.sections} if song else set())
    out = []
    for t in sorted(ticks):
        now = [p for when, p in marks if when <= t]
        if now:
            out.append((t, now[-1]))
    return out


def track_events(track, song=None):
    """Eventi di una traccia in tick assoluti: (tick, ordine, messaggio). A parita' di tick: banco e cambio di
    programma, CC, note off, note on. Con la canzone, il cambio di programma si ripete a ogni sezione.
    Il banco va scritto: batterie 128 (CC0 = 1, CC32 = 0), suoni 0. Ardour lo manda sempre col cambio di
    programma; se manca nella partitura, render e Ardour non suonano la stessa batteria."""
    ev = []
    bank = 128 if track.instrument == "gm_drums" else 0
    for t, p in program_events(track, song):
        ev.append((t, -2, mido.Message("control_change", channel=track.channel, control=0, value=bank >> 7)))
        ev.append((t, -2, mido.Message("control_change", channel=track.channel, control=32, value=bank & 127)))
        ev.append((t, -1, mido.Message("program_change", channel=track.channel, program=p)))
    for c in track.ccs:
        ev.append((c.tick, 0, mido.Message("control_change", channel=track.channel, control=c.number, value=c.value)))
    for n in track.notes:
        ev.append((n.tick, 2, mido.Message("note_on", channel=track.channel, note=n.pitch, velocity=vel(n.vel))))
        ev.append((n.tick + n.length, 1, mido.Message("note_off", channel=track.channel, note=n.pitch, velocity=0)))
    ev.sort(key=lambda e: (e[0], e[1]))
    return ev


def _midi_track(name, events):
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("track_name", name=name, time=0))
    last = 0
    for tick, _order, msg in events:
        tr.append(msg.copy(time=tick - last))
        last = tick
    return tr


def _tempo_track(song):
    tr = mido.MidiTrack()
    tr.append(mido.MetaMessage("set_tempo", tempo=mido.bpm2tempo(song.bpm), time=0))
    tr.append(mido.MetaMessage("time_signature", numerator=song.beats_per_bar, denominator=4, time=0))
    last = 0
    for name, start, _bars in song.sections:
        tick = int(song.at(start))
        tr.append(mido.MetaMessage("marker", text=name, time=tick - last))
        last = tick
    tr.append(mido.MetaMessage("end_of_track", time=int(song.end_tick) - last))
    return tr


def write(song, outdir):
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    full = mido.MidiFile(type=1, ticks_per_beat=PPQ)
    full.tracks.append(_tempo_track(song))
    paths = {}
    for t in song.tracks:
        ev = track_events(t, song)
        full.tracks.append(_midi_track(t.name, ev))
        single = mido.MidiFile(type=1, ticks_per_beat=PPQ)
        single.tracks.append(_tempo_track(song))
        single.tracks.append(_midi_track(t.name, ev))
        paths[t.name] = outdir / f"{song.name}_{t.name.lower()}.mid"
        single.save(paths[t.name])
    full.save(outdir / f"{song.name}.mid")
    check_programs(song, paths)
    return outdir / f"{song.name}.mid", paths


def check_programs(song, paths):
    """Nei .mid scritti, ogni traccia gm/gm_drums ha banco e cambio di programma a ogni sezione (riletti dal file)."""
    starts = {int(song.at(start)) for _, start, _ in song.sections}
    for t in song.tracks:
        if not t.programs:
            continue
        found, bank, tick = set(), {}, 0
        for msg in mido.MidiFile(paths[t.name]).tracks[1]:
            tick += msg.time
            if msg.type == "control_change" and msg.control in (0, 32):
                bank[msg.control] = (tick, msg.value)
            if msg.type == "program_change" and bank.get(0, (None,))[0] == tick == bank.get(32, (None,))[0]:
                found.add(tick)
        if missing := sorted(starts - found):
            raise SystemExit(f"MIDI di '{t.name}': manca banco + cambio di programma a tick {missing}")
