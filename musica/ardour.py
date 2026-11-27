"""Partitura -> sessione Ardour 9 (senza interfaccia) + export.

Sessione in renders/<canzone>/ardour/<canzone>.ardour, alla frequenza del render (48 kHz):
  - tempo della canzone, marcatori di arrangiamento per le sezioni;
  - una traccia MIDI per traccia della partitura: regione MIDI vera -> strumento -> effetto (tavolozza),
    parametri impostati (tempo, scelte della canzone), 2 uscite;
  - master con industrial_master e i guadagni calcolati dal render;
  - automazioni del fader (tracce e master: volume nel tempo, duck, fade del pezzo), gli stessi punti del render
    con interpolazione lineare (musica/automation.py);
  - vista iniziale: tutte le tracce visibili, zoom sulla canzone, gamma di note sul contenuto.

Ardour senza interfaccia non importa file .mid: le note le suonano processori Lua temporanei, il bounce le
scrive in una regione MIDI e poi i processori vengono tolti (la sessione finale non ha script).
Scoperte che stanno dietro questo codice: faust/README.md ("Prova in Ardour").
"""
import copy
import os
import shutil
import subprocess
import time
import wave
import xml.etree.ElementTree as ET
from pathlib import Path

from . import automation
from .instruments import (EFFECTS, MASTER, PALETTE, effect_param_name, effect_params, install_presets, param,
                          params_for, plugins_for, preset_label, short, uri)
from .render import SR, frames_for, sample_events

ARDOUR_LIB = Path("/usr/lib/ardour9")
MAX_SCRIPT_EVENTS = 1500        # Ardour scarta gli script Lua oltre ~45 KB
NOISE = ("locked memory", "WARNING", "ulimit", "limit", "Ardour at", "MIDI buffer", "realtime", "Reasonable Synth",
         "limits.conf", "MIDI Clock", "MTC in")
# Gli strumenti a campioni (ACE Fluid Synth) caricano il file del preset in sottofondo: se la sessione si salva
# prima, il plugin salva uno stato senza file e in Ardour resta muto. Si aspetta (e build() poi controlla):
# 2 s piu' 1 s per strumento, perche' ogni traccia carica la sua copia del file (FluidR3: 148 MB).
def wait_for_samples_lua(n):
    return (f"-- i campioni di {n} strumenti si caricano in sottofondo: si aspetta prima di salvare\n"
            f"for _ = 1, {10 * (2 + n)} do ARDOUR.LuaAPI.usleep (100000) end")


def env(data_dir=None):
    """Variabili dei wrapper ardour9-*; data_dir aggiunto al percorso dati (li' Ardour cerca gli script Lua)."""
    data = "/usr/share/ardour9" + (f":{data_dir}" if data_dir else "")
    return dict(os.environ, LD_LIBRARY_PATH=str(ARDOUR_LIB) + (":" + os.environ["LD_LIBRARY_PATH"]
                if "LD_LIBRARY_PATH" in os.environ else ""), ARDOUR_DATA_PATH=data,
                ARDOUR_CONFIG_PATH="/etc/ardour9", ARDOUR_DLL_PATH=str(ARDOUR_LIB),
                VAMP_PATH=str(ARDOUR_LIB / "vamp"), GTK_PATH=f"/etc/ardour9:{ARDOUR_LIB}")


def run_lua(script, data_dir, log=print):
    r = subprocess.run([str(ARDOUR_LIB / "luasession"), str(script)], capture_output=True, text=True,
                       timeout=900, env=env(data_dir))
    for line in (r.stdout + r.stderr).splitlines():
        if line.strip() and not any(n in line for n in NOISE):
            log(line)
    if r.returncode != 0:
        raise SystemExit(f"ardour9-lua e' uscito con codice {r.returncode}")


def sequencer_lua(events, name):
    """Processore Lua temporaneo che suona questi eventi (per il bounce: suona anche a trasporto fermo).
    Eventi di 3 byte (note, CC) o di 2 (cambio di programma: nel quarto numero -1). A parita' di istante resta
    l'ordine della partitura (cambio di programma, CC, note): l'ordinamento in Lua va reso stabile."""
    items = [f"{e[0]},{e[1]},{e[2]},{e[3] if len(e) > 3 else -1}," for e in events]
    lines = "\n".join("".join(items[i:i + 8]) for i in range(0, len(items), 8))
    return f'''ardour {{ ["type"] = "dsp", name = "{name}", category = "Utility", author = "musicaai",
  description = [[Note per il bounce in regione MIDI (generato da musica/ardour.py)]] }}
function dsp_ioconfig () return {{ {{ midi_in = 1, midi_out = 1, audio_in = 0, audio_out = 0 }} }} end
function dsp_options () return {{ time_info = true }} end
local EV = {{
{lines}
}}
local N = #EV
local idx, last = 1, -1
function dsp_run (_, _, n_samples)
  local out = {{}}
  for _, e in ipairs (midiin) do out[#out + 1] = e end
  local s0, s1 = time.sample, time.sample_end
  if s0 ~= last then
    idx = 1
    while idx <= N and EV[idx] < s0 do idx = idx + 4 end
  end
  while idx <= N and EV[idx] < s1 do
    local c = EV[idx + 3]
    local d = (c >= 0) and {{ EV[idx + 1], EV[idx + 2], c }} or {{ EV[idx + 1], EV[idx + 2] }}
    out[#out + 1] = {{ time = EV[idx] - s0 + 1, data = d }}
    idx = idx + 4
  end
  last = s1
  for k, e in ipairs (out) do e.k = k end
  table.sort (out, function (x, y) if x.time ~= y.time then return x.time < y.time end return x.k < y.k end)
  for k, e in ipairs (out) do midiout[k] = {{ time = e.time, data = e.data }} end
end
'''


def _lua_params(var, plugin, values):
    lines = []
    for name, value in values.items():
        p = param(plugin, name)
        lines.append(f'  setp ({var}, {p["which"]}, {float(value)}, "{short(plugin)}: {name}")')
    return "\n".join(lines)


def _automation_lua(control, points, label, what):
    """Automazione del controllo `control` (espressione Lua): gli stessi punti del render, interpolazione lineare
    (1 = Linear: di suo Ardour farebbe una curva per il fader), stato Play (cosi' suona e si esporta)."""
    items = [f"{s},{v:.9g}," for s, v in points]
    rows = "\n".join("    " + "".join(items[i:i + 8]) for i in range(0, len(items), 8))
    return f'''  do
    local ac = {control}
    local al = ac:alist ()
    al:set_interpolation (1)
    local P = {{
{rows}
    }}
    for i = 1, #P, 2 do al:add (Temporal.timepos_t (P[i]), P[i + 1], false, false) end
    ac:set_automation_state (ARDOUR.AutoState.Play)
    print (string.format ("  {label}: automazione {what}, %d punti", al:size ()))
  end
'''


def _gain_automation_lua(route, points, label):
    """Automazione del fader di `route`."""
    return _automation_lua(f"{route}:amp ():gain_control ()", points, label, "del volume") if points else ""


def _pan_lua(route, points, label):
    """Pan di `route` (azimut 0..1, bilanciamento di Ardour): valore fisso, o automazione se si muove."""
    if not points:
        return ""
    if len({az for _, az in points}) == 1:
        return f"  {route}:pan_azimuth_control ():set_value ({points[0][1]:.9g}, PBD.GroupControlDisposition.NoGroup)\n"
    return _automation_lua(f"{route}:pan_azimuth_control ()", points, label, "del pan")


def _plugin_automation_lua(var, p, points, label):
    """Automazione di una manopola di un plugin (Lua: LuaAPI.plugin_automation), stessi punti del render, Linear,
    stato Play. p: dict di instruments.param (which = numero tra i controlli, index = porta LV2)."""
    items = [f"{s},{v:.9g}," for s, v in points]
    rows = "\n".join("    " + "".join(items[i:i + 8]) for i in range(0, len(items), 8))
    return f'''  do
    local al = ARDOUR.LuaAPI.plugin_automation ({var}, {p["which"]})
    al:set_interpolation (1)
    local P = {{
{rows}
    }}
    for i = 1, #P, 2 do al:add (Temporal.timepos_t (P[i]), P[i + 1], false, false) end
    {var}:to_automatable ():automation_control (Evoral.Parameter (ARDOUR.AutomationType.PluginAutomation, 0, {p["index"]}), false):set_automation_state (ARDOUR.AutoState.Play)
    print (string.format ("  {label}: automazione, %d punti", al:size ()))
  end
'''


def _effects_lua(song, track, first):
    """Gli effetti della traccia (instruments.EFFECTS), dalla posizione `first` in poi: dopo strumento ed effetto
    della tavolozza, prima del fader. I plugin mono Ardour li raddoppia da se' (uno per canale)."""
    out = []
    for k, (name, eparams) in enumerate(track.effects):
        plugin, var = EFFECTS[name]["plugin"], f"e{k}"
        out.append(f'''  local {var} = ARDOUR.LuaAPI.new_plugin (s, "{plugin}", ARDOUR.PluginType.LV2, "")
  assert (not {var}:isnil (), "effetto {name} non trovato")
  assert (t:add_processor_by_index ({var}, {first + k}, nil, true) == 0, "effetto {name} non inserito")
{_lua_params(var, plugin, effect_params(song, name, eparams))}''')
        for (ename, pname) in track.effect_points:
            if ename == name:
                curve = automation.effect_curve(song, track, ename, pname, SR)
                out.append(_plugin_automation_lua(var, param(plugin, effect_param_name(name, pname)), curve,
                                                  f"{track.name}: {name} {pname}"))
    return "\n".join(out) + ("\n" if out else "")


def builder_lua(song, session_dir, tracks, length, master_settings):
    """tracks: [(traccia, [nomi dei sequencer])]"""
    blocks = []
    for track, seqs in tracks:
        inst, fx = plugins_for(song, track)
        params = params_for(song, track)
        seq_list = ", ".join(f'"{n}"' for n in seqs)
        label = preset_label(track.instrument)       # strumenti con uno stato da caricare (es. il .sf2)
        preset_lua = (f'  assert (inst:to_insert ():plugin (0):last_preset ().label == "{label}", '
                      f'"preset {label} non caricato (~/.lv2/musicaai_preset.lv2)")\n' if label else "")
        fx_lua = (f'''  local fx = ARDOUR.LuaAPI.new_plugin (s, "{uri(fx)}", ARDOUR.PluginType.LV2, "")
  assert (not fx:isnil (), "plugin {short(fx)} non trovato")
  assert (t:add_processor_by_index (fx, 1, nil, true) == 0, "{short(fx)} non inserito")
{_lua_params("fx", fx, params["fx"])}''' if fx else "")
        chain = short(inst) + (f" -> {short(fx)}" if fx else "") + "".join(f" -> {e}" for e, _ in track.effects)
        effects_lua = _effects_lua(song, track, 2 if fx else 1)
        auto_lua = (_gain_automation_lua("t", automation.track_curve(song, track, SR), track.name)
                    + _pan_lua("t", automation.pan_curve(song, track, SR), track.name))
        blocks.append(f'''
do
  local tl = s:new_midi_track (ARDOUR.ChanCount (ARDOUR.DataType ("midi"), 1), ARDOUR.ChanCount (ARDOUR.DataType ("audio"), 2),
    false, ARDOUR.PluginInfo (), nil, ARDOUR.RouteGroup (), 1, "{track.name}", ARDOUR.PresentationInfo.max_order, ARDOUR.TrackMode.Normal, true, false)
  local t = tl:front ()
  t:set_strict_io (false)
  local seqs = {{}}
  for i, sname in ipairs ({{ {seq_list} }}) do
    local seq = ARDOUR.LuaAPI.new_plugin (s, sname, ARDOUR.PluginType.Lua, "")
    assert (not seq:isnil (), "sequencer non trovato: " .. sname)
    assert (t:add_processor_by_index (seq, i - 1, nil, true) == 0, "sequencer non inserito")
    seqs[#seqs + 1] = seq
  end
  local r = t:bounce_range (0, {length}, ARDOUR.InterThreadInfo (), seqs[#seqs], true, "{track.name}", false)
  assert (not r:isnil (), "bounce non riuscito per {track.name}")
  for _, seq in ipairs (seqs) do t:remove_processor (seq, nil, true) end
  t:playlist ():add_region (r, Temporal.timepos_t (0), 1, false, 0, 0)
  local n = 0
  for _ in ARDOUR.LuaAPI.note_list (r:to_midiregion ():model ()):iter () do n = n + 1 end
  local inst = ARDOUR.LuaAPI.new_plugin (s, "{uri(inst)}", ARDOUR.PluginType.LV2, "{label}")
  assert (not inst:isnil (), "plugin {short(inst)} non trovato")
{preset_lua}  assert (t:add_processor_by_index (inst, 0, nil, true) == 0, "{short(inst)} non inserito")
{_lua_params("inst", inst, params["plugin"])}
{fx_lua}
{effects_lua}  -- con strict I/O spento la traccia prende le uscite dello strumento (4-5): il panner le spalmerebbe
  -- sul master (+3 dB). Uscite riportate a 2.
  local out = t:output ()
  while out:n_ports ():n_audio () > 2 do
    assert (out:remove_port (out:audio (out:n_ports ():n_audio () - 1), nil) == 0, "uscita non tolta")
  end
{auto_lua}  print (string.format ("  {track.name}: %d note, {chain}, uscite %d", n, out:n_ports ():n_audio ()))
end
''')
    n_loading = sum(bool(preset_label(t.instrument)) for t, _ in tracks)
    wait_lua = wait_for_samples_lua(n_loading) if n_loading else ""
    return f'''
AudioEngine:set_backend ("PulseAudio", "", "")
AudioEngine:start (false)
local s = create_session ("{session_dir}", "{song.name}", {SR})
assert (s, "sessione non creata")
local function setp (proc, which, val, what)
  assert (ARDOUR.LuaAPI.set_processor_param (proc, which, val), "parametro non impostato: " .. what)
end
local tm = Temporal.TempoMap.write_copy ()
tm:set_tempo (Temporal.Tempo ({song.bpm}, {song.bpm}, 4), Temporal.timepos_t (0))
Temporal.TempoMap.update (tm)
{"".join(blocks)}
{wait_lua}
local m = ARDOUR.LuaAPI.new_plugin (s, "{uri(MASTER)}", ARDOUR.PluginType.LV2, "")
assert (not m:isnil (), "{MASTER} non installato")
assert (s:master_out ():add_processor_by_index (m, 0, nil, true) == 0, "master non inserito")
{_lua_params("m", MASTER, master_settings)}
{_gain_automation_lua("s:master_out ()", automation.master_curve(song, SR), "Master")}
s:set_session_extents (Temporal.timepos_t (0), Temporal.timepos_t ({length}))
s:save_state ("", false, false, false, false, false)
print ("  sessione salvata")
close_session ()
'''


def finish_session(song, session_dir):
    """Marcatori delle sezioni e vista iniziale: cose che Ardour scrive solo dall'interfaccia."""
    sess_path = session_dir / f"{song.name}.ardour"
    tree = ET.parse(sess_path)
    root = tree.getroot()
    next_id = int(root.get("id-counter", "100000")) + 1

    # marcatori di arrangiamento (posizioni in tick musicali di Ardour: 1920 per quarto)
    locations = root.find("Locations")
    now = str(int(time.time()))
    for name, start, _bars in song.sections:
        pos = f"b{int(song.at(start)) * 4}"
        ET.SubElement(locations, "Location", {"id": str(next_id), "name": name, "start": pos, "end": pos,
                                              "flags": "IsMark,IsSection", "locked": "0", "timestamp": now, "cue": "0"})
        next_id += 1
    root.set("id-counter", str(next_id))

    # gamma di note di ogni traccia MIDI e altezza di riserva
    ids = {r.get("name"): r.get("id") for r in root.iter("Route")}
    state = ET.Element("GUIObjectState")
    for t in song.tracks:
        notes = [n.pitch for n in t.notes]
        ET.SubElement(state, "Object", {"id": f"rtav {ids[t.name]}", "height": "300",
                                        "note-range-min": str(max(0, min(notes) - 2)),
                                        "note-range-max": str(min(127, max(notes) + 2))})
    extra = root.find("Extra")
    if extra is None:
        extra = ET.SubElement(root, "Extra")
    ui = extra.find("UI")
    if ui is None:
        ui = ET.SubElement(extra, "UI")
    for parent in (extra, ui):
        for old in parent.findall("GUIObjectState"):
            parent.remove(old)
    ui.append(state)
    extra.append(copy.deepcopy(state))
    tree.write(sess_path, encoding="UTF-8", xml_declaration=True)

    # editor: tutte le tracce visibili ("Tutte"), zoom sull'intera canzone
    inst_path = session_dir / "instant.xml"
    if not inst_path.exists():          # lo crea Ardour alla prima apertura: lo anticipo
        inst_path.write_text(f'<?xml version="1.0" encoding="UTF-8"?>\n<instant>\n'
                             f'  <LastUsedSnapshot name="{song.name}"/>\n</instant>\n')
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
    zoom = max(1, int(frames_for(song) / (width * 0.75)))
    editor.attrib.update({"zoom": str(zoom), "left-frame": "0", "playhead": "0", "y-origin": "0",
                          "visible-track-count": "0"})
    iroot.append(editor)
    itree.write(inst_path, encoding="UTF-8", xml_declaration=True)


STAMP = ".costruita_da_musicaai"


def clear_session(session_dir, name, log=print):
    """Toglie la sessione vecchia prima di ricostruirla. Se e' stata salvata da Ardour dopo l'ultima
    costruzione (qualcuno ci ha lavorato), non la cancella: la sposta accanto con data e ora."""
    if not session_dir.exists():
        return
    stamp, sess = session_dir / STAMP, session_dir / f"{name}.ardour"
    if sess.exists() and (not stamp.exists() or sess.stat().st_mtime > stamp.stat().st_mtime + 1):
        keep = session_dir.with_name(f"{session_dir.name}_salvata_{time.strftime('%Y%m%d-%H%M%S')}")
        session_dir.rename(keep)
        log(f"  la sessione era stata modificata in Ardour: conservata in {keep}")
    else:
        shutil.rmtree(session_dir)


def mark_built(session_dir):
    (session_dir / STAMP).write_text("sessione generata: se la modifichi e la salvi in Ardour, "
                                     "la prossima costruzione la conserva invece di cancellarla\n")


def check_states(song, session_dir):
    """Gli strumenti con uno stato (es. il .sf2 di ACE Fluid Synth) devono averlo salvato nella sessione
    (plugins/<id>/stateN/state.ttl, il file collegato in externals/): senza, in Ardour sarebbero muti."""
    keys = [k for t in song.tracks for k in PALETTE[t.instrument].get("state", {})]
    if not keys:
        return
    latest = []
    for proc in (session_dir / "plugins").glob("*"):
        states = sorted(proc.glob("state*/state.ttl"), key=lambda p: int(p.parent.name[5:] or 0))
        if states:
            latest.append(states[-1].read_text(errors="replace"))
    for key in set(keys):
        found, need = sum(f"<{key}>" in text for text in latest), keys.count(key)
        if found < need:
            raise SystemExit(f"sessione: {need} strumenti dovevano salvare {key}, salvati {found}: in Ardour "
                             "sarebbero muti (campioni non ancora caricati quando la sessione e' stata salvata?)")


def build(song, outdir, master_settings, log=print):
    """Crea la sessione. Restituisce la cartella della sessione."""
    outdir = Path(outdir)
    session_dir = outdir / "ardour"
    data_dir = outdir / "ardour_lua"
    clear_session(session_dir, song.name, log)
    if data_dir.exists():
        shutil.rmtree(data_dir)
    (data_dir / "scripts").mkdir(parents=True)
    tracks = []
    for t in song.tracks:
        ev = sample_events(song, t)
        seqs = []
        for i in range(0, len(ev), MAX_SCRIPT_EVENTS):
            name = f"{song.name} {t.name} seq {i // MAX_SCRIPT_EVENTS + 1}"
            (data_dir / "scripts" / f"seq_{t.name.lower()}_{i // MAX_SCRIPT_EVENTS + 1}.lua").write_text(
                sequencer_lua(ev[i:i + MAX_SCRIPT_EVENTS], name))
            seqs.append(name)
        tracks.append((t, seqs))
    script = data_dir / "build_session.lua"
    script.write_text(builder_lua(song, session_dir, tracks, frames_for(song), master_settings))
    install_presets()                   # Ardour legge i preset all'avvio
    run_lua(script, data_dir, log)
    check_states(song, session_dir)
    shutil.rmtree(data_dir)             # gli script servivano solo al bounce
    return session_dir


def export(song, session_dir, out, log=print):
    """Esporta il mix della sessione (come File -> Esporta) con ardour9-export."""
    if out.exists():
        out.unlink()
    r = subprocess.run([str(ARDOUR_LIB / "utils" / "ardour9-export"), "-o", str(out), str(session_dir), song.name],
                       capture_output=True, text=True, timeout=1800, env=env())
    ok = out.exists()
    if ok:
        with wave.open(str(out), "rb") as w:
            ok = w.getnframes() / w.getframerate() >= song.length_seconds
    if not ok:
        log(r.stdout[-2000:] + r.stderr[-2000:])
        raise SystemExit("export di Ardour non riuscito")
    if r.returncode != 0:
        log(f"  (ardour9-export uscito con codice {r.returncode} dopo aver scritto il file)")
    return out
