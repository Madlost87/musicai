# /// script
# requires-python = ">=3.11"
# dependencies = ["mido>=1.3", "numpy>=1.26", "scipy>=1.11"]
# ///
"""Prova dei plugin dentro Ardour, senza interfaccia: sessione vera a tre tracce, export, confronto con lo sketch.

1. Legge midi/industrial_{kit,synth,voce}.mid e per ogni traccia genera processori Lua "sequencer" con note e CC
   (Ardour senza interfaccia non sa importare file .mid: lo fa solo l'editor grafico).
   I processori sono in renders/ardour/data/scripts/ (piu' d'uno per traccia: Ardour scarta script oltre ~45 KB),
   trovati via ARDOUR_DATA_PATH.
2. Con ardour9-lua crea renders/ardour/industrial/ a 48 kHz:
     Kit   : regione MIDI -> industrial_kit   -> industrial_kit_fx
     Synth : regione MIDI -> industrial_synth -> industrial_fx
     Voce  : regione MIDI -> industrial_voice -> industrial_fx
     Master: industrial_master
   Le regioni MIDI nascono dal bounce dei sequencer, che poi vengono tolti: la sessione finale
   non contiene script e le note si vedono e si modificano nella timeline come in un import.
3. Con ardour9-export la esporta in renders/ardour_industrial.wav.
4. Confronta i livelli sezione per sezione con lo sketch intero (renders/industrial.wav).

La sessione si apre con `make ardour-open`.

Uso:  uv run tools/ardour_test.py
"""
import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import mido
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SR = 48000          # la frequenza a cui lavora PipeWire: niente avviso all'apertura
SESSION_DIR = ROOT / "renders" / "ardour" / "industrial"
SESSION = "industrial"
DATA_DIR = ROOT / "renders" / "ardour" / "data"
URI = "https://faustlv2.bitbucket.io/"
# (nome traccia, file MIDI, strumento, effetto)
TRACKS = [("Kit", "industrial_kit.mid", "industrial_kit", "industrial_kit_fx"),
          ("Synth", "industrial_synth.mid", "industrial_synth", "industrial_fx"),
          ("Voce", "industrial_voce.mid", "industrial_voice", "industrial_fx")]
MASTER = "industrial_master"
NOISE = ("locked memory", "WARNING", "ulimit", "limit", "Ardour at", "MIDI buffer")


def midi_events(path):
    """Eventi del file MIDI in campioni assoluti (tempo costante)."""
    mid = mido.MidiFile(path)
    events, t = [], 0.0
    for msg in mido.merge_tracks(mid.tracks):
        t += mido.tick2second(msg.time, mid.ticks_per_beat, mido.bpm2tempo(130)) if msg.time else 0.0
        if msg.type in ("note_on", "note_off", "control_change"):
            events.append((round(t * SR), *msg.bytes()))
    events.sort(key=lambda e: (e[0], 0 if (e[1] & 0xF0) == 0x80 else 1))   # note off prima dei note on
    return events, mid.length


MAX_SCRIPT_EVENTS = 1500   # Ardour scarta gli script Lua oltre ~45 KB e i processori Lua con molti dati lo destabilizzano


def sequencer_lua(events, name):
    """Un processore Lua che emette questi eventi e lascia passare il MIDI che riceve.
    Serve solo per il bounce in una regione MIDI (suona anche a trasporto fermo: il bounce non lo avvia).
    Eventi in un'unica lista di numeri (campione, status, dato 1, dato 2, ...): poca memoria, niente tabelle per evento."""
    items = [f"{s},{a},{b},{c}," for s, a, b, c in events]
    lines = "\n".join("".join(items[i:i + 8]) for i in range(0, len(items), 8))
    return f'''ardour {{ ["type"] = "dsp", name = "{name}", category = "Utility", author = "musicaai",
  description = [[Parte delle note di una traccia (generato da tools/ardour_test.py)]] }}
function dsp_ioconfig () return {{ {{ midi_in = 1, midi_out = 1, audio_in = 0, audio_out = 0 }} }} end
function dsp_options () return {{ time_info = true }} end
local EV = {{
{lines}
}}
local N = #EV
local idx, last = 1, -1
function dsp_run (_, _, n_samples)
  local out = {{}}
  for _, e in ipairs (midiin) do out[#out + 1] = e end   -- lascia passare le note dei sequencer precedenti
  local s0, s1 = time.sample, time.sample_end
  if s0 ~= last then   -- partenza o salto: ritrova il punto nella lista
    idx = 1
    while idx <= N and EV[idx] < s0 do idx = idx + 4 end
  end
  while idx <= N and EV[idx] < s1 do
    out[#out + 1] = {{ time = EV[idx] - s0 + 1, data = {{ EV[idx + 1], EV[idx + 2], EV[idx + 3] }} }}
    idx = idx + 4
  end
  last = s1
  table.sort (out, function (x, y) return x.time < y.time end)
  for k, e in ipairs (out) do midiout[k] = e end
end
'''


def builder_lua(tracks, length_samples):
    """tracks: [(nome traccia, [nomi dei sequencer], strumento, effetto)]"""
    blocks = []
    for name, seqs, inst, fx in tracks:
        seq_list = ", ".join(f'"{n}"' for n in seqs)
        blocks.append(f'''
do
  local tl = s:new_midi_track (ARDOUR.ChanCount (ARDOUR.DataType ("midi"), 1), ARDOUR.ChanCount (ARDOUR.DataType ("audio"), 2),
    false, ARDOUR.PluginInfo (), nil, ARDOUR.RouteGroup (), 1, "{name}", ARDOUR.PresentationInfo.max_order, ARDOUR.TrackMode.Normal, true, false)
  local t = tl:front ()
  t:set_strict_io (false)
  -- 1. i sequencer suonano le note, il bounce le scrive in una regione MIDI vera; poi i sequencer spariscono
  --    (i processori Lua con molti dati mandano in crash Ardour 9.8 quando gli si aggiunge uno strumento)
  local seqs = {{}}
  for i, sname in ipairs ({{ {seq_list} }}) do
    local seq = ARDOUR.LuaAPI.new_plugin (s, sname, ARDOUR.PluginType.Lua, "")
    assert (not seq:isnil (), "sequencer non trovato: " .. sname)
    assert (t:add_processor_by_index (seq, i - 1, nil, true) == 0, "sequencer non inserito")
    seqs[#seqs + 1] = seq
  end
  local r = t:bounce_range (0, {length_samples}, ARDOUR.InterThreadInfo (), seqs[#seqs], true, "{name}", false)
  assert (not r:isnil (), "bounce non riuscito per {name}")
  for _, seq in ipairs (seqs) do t:remove_processor (seq, nil, true) end
  t:playlist ():add_region (r, Temporal.timepos_t (0), 1, false, 0, 0)
  local n = 0
  for _ in ARDOUR.LuaAPI.note_list (r:to_midiregion ():model ()):iter () do n = n + 1 end
  print (string.format ("  {name}: regione MIDI con %d note", n))
  -- 2. strumento ed effetto
  local inst = ARDOUR.LuaAPI.new_plugin (s, "{URI}{inst}", ARDOUR.PluginType.LV2, "")
  local fx = ARDOUR.LuaAPI.new_plugin (s, "{URI}{fx}", ARDOUR.PluginType.LV2, "")
  assert (not inst:isnil () and not fx:isnil (), "plugin LV2 non trovati per {name} (make install-plugins?)")
  assert (t:add_processor_by_index (inst, 0, nil, true) == 0, "{inst} non inserito")
  assert (t:add_processor_by_index (fx, 1, nil, true) == 0, "{fx} non inserito")
  -- con strict I/O spento la traccia prende tante uscite quante ne ha lo strumento (4-5): il panner
  -- spalmerebbe lo stereo su tutte e il master lo riceverebbe 3 dB piu' forte. Uscite riportate a 2.
  local out = t:output ()
  while out:n_ports ():n_audio () > 2 do
    assert (out:remove_port (out:audio (out:n_ports ():n_audio () - 1), nil) == 0, "uscita non tolta")
  end
  print (string.format ("  {name}: uscite della traccia %d audio", t:output ():n_ports ():n_audio ()))
  for i = 0, 1 do
    local pi = t:nth_plugin (i):to_insert ()
    print (string.format ("  {name}: %s  in %d audio / out %d audio", t:nth_plugin (i):display_name (),
      pi:input_streams ():n_audio (), pi:output_streams ():n_audio ()))
  end
end
''')
    return f'''
AudioEngine:set_backend ("PulseAudio", "", "")
AudioEngine:start (false)
local s = create_session ("{SESSION_DIR}", "{SESSION}", {SR})
assert (s, "sessione non creata")
-- tempo 130 nella griglia, prima del bounce: le regioni MIDI cadono sulle battute giuste
local ok, err = pcall (function ()
  local tm = Temporal.TempoMap.write_copy ()
  tm:set_tempo (Temporal.Tempo (130, 130, 4), Temporal.timepos_t (0))
  Temporal.TempoMap.update (tm)
end)
print (ok and "  tempo 130 impostato" or ("  tempo non impostato: " .. tostring (err)))
{"".join(blocks)}
local m = ARDOUR.LuaAPI.new_plugin (s, "{URI}{MASTER}", ARDOUR.PluginType.LV2, "")
assert (not m:isnil (), "{MASTER} non trovato")
assert (s:master_out ():add_processor_by_index (m, 0, nil, true) == 0, "master non inserito")
print ("  Master: " .. m:display_name ())
s:set_session_extents (Temporal.timepos_t (0), Temporal.timepos_t ({length_samples}))
s:save_state ("", false, false, false, false, false)
print ("sessione salvata")
close_session ()
'''


def ardour_env():
    """Le variabili dei wrapper ardour9-lua / ardour9-export, piu' renders/ardour/data nel percorso dati:
    li' sta scripts/industrial_seq.lua, cosi' Ardour lo trova per nome senza installarlo nella tua configurazione.
    (I wrapper impostano ARDOUR_DATA_PATH da soli, per questo chiamo direttamente i programmi.)"""
    return dict(os.environ,
                LD_LIBRARY_PATH="/usr/lib/ardour9" + (":" + os.environ["LD_LIBRARY_PATH"] if "LD_LIBRARY_PATH" in os.environ else ""),
                ARDOUR_DATA_PATH=f"/usr/share/ardour9:{DATA_DIR}",
                ARDOUR_CONFIG_PATH="/etc/ardour9", ARDOUR_DLL_PATH="/usr/lib/ardour9",
                VAMP_PATH="/usr/lib/ardour9/vamp", GTK_PATH="/etc/ardour9:/usr/lib/ardour9")


def run_lua(script_path):
    r = subprocess.run(["/usr/lib/ardour9/luasession", str(script_path)], capture_output=True, text=True,
                       timeout=300, env=ardour_env())
    for line in (r.stdout + r.stderr).splitlines():
        if line.strip() and not any(n in line for n in NOISE):
            print(line)
    if r.returncode != 0:
        raise SystemExit(f"ardour9-lua e' uscito con codice {r.returncode}")


def load_levels():
    spec = importlib.util.spec_from_file_location("levels", ROOT / "tools" / "levels.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def section_levels(lv, path, sections, bpm):
    import wave
    with wave.open(str(path), "rb") as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).mean(1) / 32767
    bands = {name: lv.band(x, lo, hi, sr) for name, (lo, hi) in lv.BANDS.items()}
    bar, start, rows = 240 / bpm, 0, []
    for name, nbars in sections:
        sl = slice(int(start * bar * sr), int((start + nbars) * bar * sr))
        rows.append([lv.db(x[sl])] + [lv.db(bands[b][sl]) for b in lv.BANDS])
        start += nbars
    return np.array(rows)


def print_comparison(lv, sections, a, b, title):
    offset = np.mean(a[:, 0] - b[:, 0])
    print(f"\n{title}. Scarto medio di volume {offset:+.1f} dB (positivo = Ardour piu' forte),")
    print("tolto dalle differenze qui sotto: restano le differenze di equilibrio tra sezioni e bande.\n")
    print(f"{'sezione':14s} {'totale':>8s} " + " ".join(f"{k:>14s}" for k in lv.BANDS))
    for (name, _), ra, rb in zip(sections, a, b):
        d = ra - rb - offset
        print(f"{name:14s} {d[0]:8.1f} " + " ".join(f"{v:14.1f}" for v in d[1:]))


def read_stereo(path):
    import wave
    with wave.open(str(path), "rb") as w:
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()) / 32767


def write_gui_state(length_samples):
    """Vista iniziale per chi apre la sessione (make ardour-open): tutte le tracce visibili e adattate
    all'altezza della finestra, zoom sul pezzo intero, gamma di note di ogni traccia MIDI sul suo contenuto.
    Senza interfaccia Ardour non scrive questo stato: lo scrivo io, nei posti dove l'interfaccia lo cerca.
      - instant.xml della sessione, nodo <Editor>: zoom (campioni per pixel), visible-track-count = 0 ("Tutte")
      - industrial.ardour, <Extra><UI><GUIObjectState>: <Object id="rtav <id traccia>"> con note-range-min/max
    Al primo salvataggio dall'interfaccia Ardour riscrive tutto con lo stato reale."""
    import copy
    import xml.etree.ElementTree as ET

    sess_path = SESSION_DIR / f"{SESSION}.ardour"
    tree = ET.parse(sess_path)
    root = tree.getroot()
    ids = {r.get("name"): r.get("id") for r in root.iter("Route")}
    state = ET.Element("GUIObjectState")
    ranges = []
    for name, mid, _inst, _fx in TRACKS:
        notes = [m.note for m in mido.MidiFile(ROOT / "midi" / mid) if m.type == "note_on" and m.velocity > 0]
        lo, hi = max(0, min(notes) - 2), min(127, max(notes) + 2)
        ET.SubElement(state, "Object", {"id": f"rtav {ids[name]}", "height": "300",
                                        "note-range-min": str(lo), "note-range-max": str(hi)})
        ranges.append(f"{name} {lo}-{hi}")
    extra = root.find("Extra")
    if extra is None:
        extra = ET.SubElement(root, "Extra")
    ui = extra.find("UI")
    if ui is None:
        ui = ET.SubElement(extra, "UI")
    for parent in (extra, ui):
        for old in parent.findall("GUIObjectState"):
            parent.remove(old)
    ui.append(state)                     # dove lo legge l'interfaccia di Ardour
    extra.append(copy.deepcopy(state))   # copia di riserva: se non serve, Ardour la ignora
    tree.write(sess_path, encoding="UTF-8", xml_declaration=True)

    # editor: parto dalle impostazioni globali di Ardour dell'utente (se ci sono), cambio solo vista e zoom
    inst_path = SESSION_DIR / "instant.xml"
    itree = ET.parse(inst_path)
    iroot = itree.getroot()
    for old in iroot.findall("Editor"):
        iroot.remove(old)
    editor, width = None, 1920
    glob = Path.home() / ".config" / "ardour9" / "instant.xml"
    if glob.exists():
        g = ET.parse(glob).getroot()
        if g.find("Editor") is not None:
            editor = copy.deepcopy(g.find("Editor"))
        if g.find("Main") is not None and g.find("Main").get("w"):
            width = int(g.find("Main").get("w"))
    if editor is None:
        editor = ET.Element("Editor")
    editor.attrib.pop("id", None)
    zoom = max(1, int(length_samples / (width * 0.75)))   # ~3/4 della finestra: il resto sono intestazioni
    editor.attrib.update({"zoom": str(zoom), "left-frame": "0", "playhead": "0", "y-origin": "0",
                          "visible-track-count": "0"})
    iroot.append(editor)
    itree.write(inst_path, encoding="UTF-8", xml_declaration=True)
    print(f"Vista iniziale: tutte le tracce visibili, zoom {zoom} campioni/pixel, note {', '.join(ranges)}")


def main():
    if "--vista" in sys.argv:            # solo la vista iniziale, sulla sessione gia' costruita
        length = max(mido.MidiFile(ROOT / "midi" / mid).length for _n, mid, _i, _f in TRACKS)
        write_gui_state(int((length + 3) * SR))
        return
    work = ROOT / "renders" / "ardour"
    work.mkdir(parents=True, exist_ok=True)
    # se la sessione e' stata modificata e salvata in Ardour, la conserva con data e ora invece di cancellarla
    sys.path.insert(0, str(ROOT))
    from musica.ardour import clear_session
    clear_session(SESSION_DIR, SESSION)
    if (work / "industrial_kit").exists():                # la prova del solo kit (27/11 mattina)
        shutil.rmtree(work / "industrial_kit")
    scripts = DATA_DIR / "scripts"
    if scripts.exists():
        shutil.rmtree(scripts)
    scripts.mkdir(parents=True)

    tracks, length, total = [], 0.0, 0
    for name, mid, inst, fx in TRACKS:
        events, mlen = midi_events(ROOT / "midi" / mid)
        length = max(length, mlen)
        seqs = []
        for i in range(0, len(events), MAX_SCRIPT_EVENTS):
            k = i // MAX_SCRIPT_EVENTS + 1
            seq = f"{name} seq {k}"
            (scripts / f"{name.lower()}_seq_{k}.lua").write_text(sequencer_lua(events[i:i + MAX_SCRIPT_EVENTS], seq))
            seqs.append(seq)
        tracks.append((name, seqs, inst, fx))
        total += len(events)
    builder = work / "build_session.lua"
    builder.write_text(builder_lua(tracks, int((length + 3) * SR)))
    print(f"Sessione Ardour: {len(TRACKS)} tracce, {total} eventi MIDI, {length:.1f} s, {SR} Hz")
    run_lua(builder)

    out = ROOT / "renders" / "ardour_industrial.wav"
    print("Export con ardour9-export ...")
    if out.exists():
        out.unlink()
    r = subprocess.run(["/usr/lib/ardour9/utils/ardour9-export", "-o", str(out), str(SESSION_DIR), SESSION],
                       capture_output=True, text=True, timeout=1800, env=ardour_env())
    # ardour9-export 9.8 a volte va in crash in chiusura ("double free") dopo aver scritto il file:
    # conta che il file sia completo, non il codice d'uscita
    import wave
    ok = out.exists()
    if ok:
        with wave.open(str(out), "rb") as w:
            ok = w.getnframes() / w.getframerate() >= length
    if not ok:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit("export non riuscito")
    if r.returncode != 0:
        print(f"  (ardour9-export e' uscito con codice {r.returncode} dopo aver scritto il file: file completo, proseguo)")
    write_gui_state(int((length + 3) * SR))
    from musica.ardour import mark_built
    mark_built(SESSION_DIR)

    x = read_stereo(out)
    peak = np.max(np.abs(x))
    at_ceiling = np.mean(np.abs(x) > 10 ** (-1.05 / 20))
    print(f"Export: picco {20 * np.log10(peak):.1f} dBFS, campioni al tetto di -1 dBFS {100 * at_ceiling:.2f}%")

    print("Sketch intero ...")
    subprocess.run(["uv", "run", "sketches/industrial.py"], cwd=ROOT, check=True, capture_output=True)
    lv = load_levels()
    bpm, sections = lv.sketch_sections()
    a = section_levels(lv, out, sections, bpm)
    b = section_levels(lv, ROOT / "renders" / "industrial.wav", sections, bpm)
    print_comparison(lv, sections, a, b, "Ardour (tre tracce + master) contro sketch")


if __name__ == "__main__":
    main()
