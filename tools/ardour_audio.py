#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# ///
"""Prima di aprire Ardour (lo lanciano `make song-open` e `make ardour-open`).

1. Nessun altro Ardour aperto: Ardour apre una sessione alla volta, e due Ardour insieme si contendono l'audio
   e il file delle impostazioni. Se ce n'e' gia' uno, esce con errore e dice quale. `ardour_on()` serve anche
   a tools/song.py: non ricostruisce una sessione che Ardour ha aperta.
2. Sistema audio PulseAudio. Ardour riparte con l'ultimo sistema scelto nella finestra dell'audio (blocco
   AudioMIDISetup di ~/.config/ardour9/config; con ARDOUR_TRY_AUTOSTART_ENGINE lo avvia senza finestra).
   Con ALSA Ardour si scontra con PipeWire: chiede la scheda (ardour-request-device), PipeWire la lascia,
   Ardour non riesce ad aprirla per suonare e il computer resta muto, anche le altre app
   (`pactl info`: "Default Sink: auto_null"). PulseAudio passa da PipeWire e convive con tutto; le sessioni
   generate collegano il master a system:playback_1/2, le porte di quel sistema.
   Se l'ultimo sistema non e' PulseAudio lo rimette (o lo aggiunge), dopo aver copiato il file accanto
   (config.salvata_<data>). Il resto del file non cambia.

Uso: python3 tools/ardour_audio.py
"""
import os
import re
import shutil
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

CONFIG = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config") / "ardour9" / "config"
BACKEND = "PulseAudio"
# un sistema PulseAudio come lo scrive Ardour 9.8: un solo dispositivo, nessun MIDI esterno
NEW_STATE = {
    "backend": BACKEND, "driver": "", "device": "Default Playback", "input-device": "", "output-device": "",
    "sample-rate": "48000", "buffer-size": "1024", "n-periods": "0", "input-latency": "0",
    "output-latency": "0", "lm-input": "", "lm-output": "", "active": "1", "use-buffered-io": "0",
    "midi-option": "",
}


def open_ardours():
    """(pid, argomenti, cartella di lavoro) di ogni Ardour con interfaccia aperto (/usr/lib/ardour9/ardour-9.x.y)."""
    found = []
    for proc in Path("/proc").iterdir():
        if not proc.name.isdigit():
            continue
        try:
            args = (proc / "cmdline").read_bytes().split(b"\0")
            if not re.fullmatch(rb"ardour-\d[\d.]*", os.path.basename(args[0])):
                continue
            cwd = Path(os.readlink(proc / "cwd"))
        except OSError:
            continue
        found.append((int(proc.name), [a.decode(errors="replace") for a in args[1:] if a], cwd))
    return found


def ardour_on(session_dir):
    """pid degli Ardour che possono avere aperta questa sessione: aperti su di lei, o senza dire su cosa (dal
    menu). Ricostruirla sotto di loro non serve: suonano la versione vecchia e, salvando, la sovrascrivono.
    La usa tools/song.py prima di ricostruire una sessione."""
    session_dir = Path(session_dir).resolve()
    pids = []
    for pid, args, cwd in open_ardours():
        opened = [(cwd / a).resolve() for a in args if not a.startswith("-")]
        if not opened or any(p == session_dir or session_dir in p.parents for p in opened):
            pids.append(pid)
    return pids


def ensure_pulseaudio():
    """Rende PulseAudio il sistema con cui Ardour riparte. Ritorna la riga da stampare, None se era gia' cosi'."""
    if not CONFIG.exists():
        return "audio: Ardour non ha ancora impostazioni; se compare la finestra dell'audio: PulseAudio, poi Start"
    text = CONFIG.read_text(encoding="utf-8")
    block = re.search(r"<EngineStates\s*/>|<EngineStates>.*?</EngineStates>", text, re.S)
    states = ET.fromstring(block.group(0)) if block else ET.Element("EngineStates")
    entries = states.findall("State")
    active = [s for s in entries if s.get("active") == "1"]
    if active and all(s.get("backend") == BACKEND for s in active):
        return None

    before = ", ".join(sorted({s.get("backend", "?") for s in active})) or "nessuno"
    for s in entries:
        s.set("active", "0")
    pulse = [s for s in entries if s.get("backend") == BACKEND]
    if pulse:                                   # c'era gia': si riprende il piu' recente, con le sue misure
        chosen = max(pulse, key=lambda s: int(s.get("lru") or 0))
        states.remove(chosen)
    else:
        chosen = ET.Element("State", NEW_STATE)
        ET.SubElement(chosen, "MIDIDevices")
    chosen.set("active", "1")
    chosen.set("lru", str(int(time.time())))
    states.insert(0, chosen)

    if block:                                   # si riscrive solo il blocco EngineStates, rientrato come prima
        line = text.rfind("\n", 0, block.start()) + 1
        ET.indent(states, space="  ", level=(block.start() - line) // 2)
        new = text[:block.start()] + ET.tostring(states, encoding="unicode") + text[block.end():]
    else:                                       # nessun blocco: si aggiunge in fondo a <Extra>
        extra = re.search(r"\n([ \t]*)</Extra>", text)
        if not extra:
            return "audio: non trovo dove scriverlo; se compare la finestra dell'audio: PulseAudio, poi Start"
        pad = extra.group(1) + "  "
        ET.indent(states, space="  ", level=len(pad) // 2 + 1)
        new = (text[:extra.start()] + f"\n{pad}<AudioMIDISetup>\n{pad}  " + ET.tostring(states, encoding="unicode")
               + f"\n{pad}</AudioMIDISetup>" + text[extra.start():])
    ET.fromstring(new.encode("utf-8"))          # deve restare XML valido, altrimenti non si scrive niente

    backup = CONFIG.with_name(f"config.salvata_{time.strftime('%Y%m%d_%H%M%S')}")
    shutil.copy2(CONFIG, backup)
    tmp = CONFIG.with_name("config.musicaai.tmp")
    tmp.write_text(new, encoding="utf-8")
    shutil.copymode(CONFIG, tmp)
    os.replace(tmp, CONFIG)
    return f"audio di Ardour: {BACKEND} (prima: {before}; impostazioni di prima in {backup})"


def main():
    running = open_ardours()
    if running:
        for pid, args, _ in running:
            print(f"Ardour e' gia' aperto (pid {pid}){': ' + ' '.join(args) if args else ''}")
        print("Chiudilo prima di riaprire: una sessione alla volta, e due Ardour si contendono l'audio.")
        return 1
    msg = ensure_pulseaudio()
    if msg:
        print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
