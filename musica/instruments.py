"""La tavolozza: per ogni strumento della partitura, il plugin LV2 che lo suona e l'effetto che lo segue.

Gli stessi plugin servono al render (musica.render, con build/lv2render) e alla DAW (musica.ardour):
per questo il render e la sessione suonano uguali per costruzione. Due famiglie di strumenti:
  - i nostri, scritti in Faust (faust/*.dsp, installati in ~/.lv2): kit, synth, voce;
  - quelli che vengono con Ardour, come ACE Fluid Synth: suona campioni di strumenti veri da un file .sf2
    (la raccolta FluidR3, pacchetto soundfont-fluid). Il file da caricare sta nello "stato" del plugin: qui
    diventa un preset LV2 (~/.lv2/musicaai_preset.lv2) che il render e Ardour caricano allo stesso modo, e che
    la sessione salva con se'.
Uno strumento nuovo = un .dsp in faust/ + una riga qui, oppure un plugin di Ardour (col suo stato) + una riga qui.
"""
import functools
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LV2_DIR = Path.home() / ".lv2"
URI = "https://faustlv2.bitbucket.io/"           # i nostri plugin Faust: URI + nome
LV2RENDER = ROOT / "build" / "lv2render"
MASTER = "industrial_master"
# dove lilv cerca i plugin: i nostri, quelli del sistema, quelli che vengono con Ardour (ACE ...)
LV2_PATH = os.pathsep.join([str(LV2_DIR), "/usr/local/lib/lv2", "/usr/lib/lv2", "/usr/lib/ardour9/LV2"])
FLUID = "urn:ardour:a-fluidsynth"                # ACE Fluid Synth, incluso in Ardour
FLUIDR3 = Path("/usr/share/soundfonts/FluidR3_GM.sf2")   # strumenti General MIDI campionati (soundfont-fluid)
PRESETS = LV2_DIR / "musicaai_preset.lv2"

# Preset del synth con le manopole (industrial_synth2, pacchetto 1.3): manopole per nome, le altre restano ai
# valori di partenza, che ricalcano il basso di oggi. Senza preset, "synth" e' industrial_synth com'e' sempre stato
# (le canzoni gia' fatte restano identiche). Nomi delle manopole: lv2render --ports, o faust/industrial.lib.
SYNTH2 = "industrial_synth2"
CUTOFF = "cutoff (CC74: 0 = 100 Hz, 127 = 8 kHz)"   # 0..127 come il CC74: 64 = 910 Hz, 90 = 2.2 kHz
SYNTH_PRESETS = {
    "basso": {},
    "pad": {CUTOFF: 90, "stonatura": 0.7, "unisono": 1.0, "larghezza": 0.9, "sub": 0.0, "risonanza": 0.15,
            "inviluppo filtro": 0.5, "decadimento filtro": 1.2, "attacco": 0.5, "decadimento": 2.0, "sostegno": 0.8,
            "rilascio": 1.5, "sabbia": 0.0, "spinta": 0.9, "tono": 9000, "mandata riverbero": 0.35,
            "mandata delay": 0.08},
    "lead": {CUTOFF: 85, "forma": 0.35, "stonatura": 0.2, "unisono": 0.5, "larghezza": 0.5, "sub": 0.15,
             "risonanza": 0.35, "inviluppo filtro": 1.5, "decadimento filtro": 0.25, "attacco": 0.005,
             "decadimento": 0.4, "sostegno": 0.75, "rilascio": 0.15, "sabbia": 0.08, "spinta": 2.0, "tono": 6500,
             "mandata riverbero": 0.15, "mandata delay": 0.35},
    "pluck": {CUTOFF: 70, "stonatura": 0.15, "unisono": 0.3, "larghezza": 0.6, "sub": 0.1, "risonanza": 0.3,
              "inviluppo filtro": 3.0, "decadimento filtro": 0.12, "attacco": 0.001, "decadimento": 0.25,
              "sostegno": 0.0, "rilascio": 0.2, "sabbia": 0.0, "spinta": 1.3, "tono": 7500,
              "mandata riverbero": 0.25, "mandata delay": 0.3},
}

# plugin = strumento (nome di un nostro plugin Faust, oppure URI intero); fx = effetto dopo (None: nessuno)
# outs = uscite audio dello strumento (= ingressi dell'effetto; senza effetto devono essere 2)
# bpm  = parametri che seguono il tempo della canzone: (plugin o fx, nome del parametro)
# state = stato da caricare nel plugin (proprieta' LV2 -> valore; un Path diventa un file): va nel preset
PALETTE = {
    "kit":   {"plugin": "industrial_kit", "fx": "industrial_kit_fx", "outs": 5, "bpm": [("plugin", "bpm")]},
    "synth": {"plugin": "industrial_synth", "fx": "industrial_fx", "outs": 4, "bpm": [("fx", "bpm")],
              "presets": {name: {"plugin": SYNTH2, "params": p} for name, p in SYNTH_PRESETS.items()}},
    # basso acido alla 303, monofonico: note legate = scivolata (Track.slide), note forti = accento
    "acido": {"plugin": "industrial_acid", "fx": "industrial_fx", "outs": 4, "bpm": [("fx", "bpm")]},
    "voice": {"plugin": None, "fx": "industrial_fx", "outs": 4, "bpm": [("fx", "bpm")]},  # plugin: voce_<canzone>
    # pianoforte a coda campionato: FluidR3, programma 0 del General MIDI (quello che FluidSynth suona da
    # se'); ha gia' un suo riverbero leggero, niente effetto dopo.
    # tolerance_db: FluidSynth applica le note a blocchi di 64 campioni (1,3 ms) contati da quando parte, e in
    # Ardour parte prima che nel render: dove le note gravi si sovrappongono, il livello di una banda puo'
    # spostarsi fino a ~1 dB (verificato col solo render, spostando la partenza di 37 campioni)
    "piano": {"plugin": FLUID, "fx": None, "outs": 2, "bpm": [], "state": {f"{FLUID}:sf2file": FLUIDR3},
              "tolerance_db": 1.0},
    # tutti i suoni General MIDI di FluidR3, stesso plugin del piano: il suono lo sceglie il cambio di programma
    # (Song.track(..., sound=...), Track.switch), ripetuto a ogni sezione (musica/midi.py). Nomi: musica/gm.py
    "gm": {"plugin": FLUID, "fx": None, "outs": 2, "bpm": [], "state": {f"{FLUID}:sf2file": FLUIDR3},
           "tolerance_db": 1.0},
    # le 31 batterie di FluidR3: canale 10, dove FluidSynth usa il banco delle batterie (kit=...)
    "gm_drums": {"plugin": FLUID, "fx": None, "outs": 2, "bpm": [], "state": {f"{FLUID}:sf2file": FLUIDR3},
                 "tolerance_db": 1.0},
}


# ---------------------------------------------------------------- effetti (pacchetto 1.4)
# Catalogo: nome italiano -> plugin LV2 gia' sul computer (riverberi Dragonfly, effetti ACE di Ardour). Si
# aggiungono a una traccia dopo lo strumento e il suo effetto della tavolozza, prima del fader, nell'ordine scritto
# (Song.track(..., effects=[...])). Parametri: alias italiani o nomi del plugin (lv2render --ports), nelle sue unita'.
# Misurato il 27/11:
#   - un plugin mono (eco, eq) su una traccia stereo: Ardour ne mette due copie, una per canale; il render pure;
#   - ingressi in piu' (il sidechain del compressore): silenzio, nel render e in Ardour;
#   - Ardour aggiorna le manopole automatizzate all'inizio di ogni blocco da 1024 campioni (una scaletta lungo la
#     retta); il render a ogni blocco da 512: differenze di millesimi;
#   - sala e stanza hanno una modulazione che dipende da quando partono: la coda cambia forma, il livello no
#     (0.1-0.2 dB); plate, riflessioni e riverbero ACE sono sempre identici.
EFFECTS = {
    "sala": {"plugin": "https://github.com/michaelwillis/dragonfly-reverb",
             "alias": {"secco": "Dry Level", "prime": "Early Level", "riverbero": "Late Level", "grandezza": "Size",
                       "larghezza": "Width", "predelay": "Predelay", "durata": "Decay"}},
    "stanza": {"plugin": "urn:dragonfly:room",
               "alias": {"secco": "Dry Level", "prime": "Early Level", "riverbero": "Late Level", "grandezza": "Size",
                         "larghezza": "Width", "predelay": "Predelay", "durata": "Decay"}},
    "plate": {"plugin": "urn:dragonfly:plate",
              "alias": {"secco": "Dry Level", "riverbero": "Wet Level", "larghezza": "Width", "predelay": "Predelay",
                        "durata": "Decay"}},
    "riflessioni": {"plugin": "urn:dragonfly:early",
                    "alias": {"secco": "Dry Level", "riverbero": "Wet Level", "grandezza": "Size",
                              "larghezza": "Width"}},
    "riverbero": {"plugin": "urn:ardour:a-reverb", "alias": {"mix": "Blend", "grandezza": "Room Size"}},
    "eco": {"plugin": "urn:ardour:a-delay",          # "sedicesimi": il tempo dell'eco col tempo della canzone
            "alias": {"mix": "Dry/Wet", "ripetizioni": "Feedback", "tempo": "Time", "scurimento": "LPF"}},
    "eq": {"plugin": "urn:ardour:a-eq",
           "alias": {"bassi": "Gain L", "medi": "Gain 2", "acuti": "Gain H", "volume": "Master Gain"}},
    "compressore": {"plugin": "urn:ardour:a-comp#stereo",
                    "alias": {"soglia": "Threshold", "rapporto": "Ratio", "attacco": "Attack", "rilascio": "Release",
                              "guadagno": "Makeup"}},
}


def effect_param_name(effect, name):
    """Nome del parametro nel plugin (gli alias italiani diventano i nomi del plugin)."""
    return EFFECTS[effect]["alias"].get(name, name)


def effect_params(song, effect, params):
    """Parametri di un effetto per nome del plugin; i "sedicesimi" dell'eco diventano millisecondi (tempo canzone)."""
    out = {}
    for k, v in params.items():
        if effect == "eco" and k == "sedicesimi":
            out["Time"] = v * 60000.0 / song.bpm / 4.0
        else:
            out[effect_param_name(effect, k)] = v
    return out


def audio_ports(plugin):
    """(ingressi, uscite) audio del plugin."""
    p = ports(plugin)
    return (sum(q["kind"] == "audio" and q["input"] for q in p), sum(q["kind"] == "audio" and not q["input"] for q in p))


def uri(plugin):
    """URI LV2: i nostri plugin si chiamano per nome (industrial_kit), gli altri con l'URI intero."""
    return plugin if ":" in plugin else URI + plugin


def short(plugin):
    """Nome breve da mostrare (a-fluidsynth per urn:ardour:a-fluidsynth)."""
    return plugin.rsplit(":", 1)[-1].rsplit("/", 1)[-1] if ":" in plugin else plugin


def lv2_env():
    return dict(os.environ, LV2_PATH=LV2_PATH)


def voice_plugin(song):
    return f"voce_{song.name}"


def plugins_for(song, track):
    p = PALETTE[track.instrument]
    if track.preset:
        return p["presets"][track.preset]["plugin"], p["fx"]
    return (voice_plugin(song) if track.instrument == "voice" else p["plugin"]), p["fx"]


def params_for(song, track):
    """Parametri da impostare: {"plugin": {nome: valore}, "fx": {...}} (tempo della canzone, preset, scelte della
    traccia: queste ultime vincono)."""
    preset = PALETTE[track.instrument]["presets"][track.preset]["params"] if track.preset else {}
    out = {"plugin": {**preset, **track.plugin_params}, "fx": dict(track.fx_params)}
    for where, name in PALETTE[track.instrument]["bpm"]:
        out[where].setdefault(name, song.bpm)
    return out


# ---------------------------------------------------------------- preset (stato da caricare nello strumento)
def preset_label(instrument):
    """Nome del preset: cosi' lo trova Ardour (e lo mostra nel menu dei preset del plugin)."""
    return f"musicaai {instrument}" if PALETTE[instrument].get("state") else ""


def preset_file(instrument):
    """File del preset dello strumento (None se non ne ha). Prima va chiamata install_presets()."""
    return PRESETS / f"{instrument}.ttl" if PALETTE[instrument].get("state") else None


PREFIXES = """@prefix atom: <http://lv2plug.in/ns/ext/atom#> .
@prefix lv2: <http://lv2plug.in/ns/lv2core#> .
@prefix pset: <http://lv2plug.in/ns/ext/presets#> .
@prefix rdfs: <http://www.w3.org/2000/01/rdf-schema#> .
@prefix state: <http://lv2plug.in/ns/ext/state#> .
"""


def install_presets():
    """Scrive in ~/.lv2/musicaai_preset.lv2 un preset per ogni strumento con uno stato (es. il .sf2 di ACE
    Fluid Synth). Ardour li legge all'avvio. Da chiamare una volta, prima dei render in parallelo."""
    manifest = [PREFIXES]
    files = {}
    for name, p in PALETTE.items():
        if not p.get("state"):
            continue
        props = []
        for key, value in p["state"].items():
            if isinstance(value, Path):
                if not value.exists():
                    raise SystemExit(f"strumento {name}: manca {value} (FluidR3: sudo pacman -S soundfont-fluid)")
                props.append(f'<{key}> "{value}"^^atom:Path')
            else:
                props.append(f'<{key}> "{value}"')
        files[f"{name}.ttl"] = (f'{PREFIXES}\n<>\n\ta pset:Preset ;\n\tlv2:appliesTo <{uri(p["plugin"])}> ;\n'
                                f'\trdfs:label "{preset_label(name)}" ;\n\tstate:state [\n\t\t'
                                + " ;\n\t\t".join(props) + "\n\t] .\n")
        manifest.append(f'<{name}.ttl>\n\ta pset:Preset ;\n\tlv2:appliesTo <{uri(p["plugin"])}> ;\n'
                        f'\trdfs:seeAlso <{name}.ttl> .\n')
    files["manifest.ttl"] = "\n".join(manifest)
    PRESETS.mkdir(parents=True, exist_ok=True)
    for fname, text in files.items():
        path = PRESETS / fname
        if not path.exists() or path.read_text() != text:
            path.write_text(text)


# ---------------------------------------------------------------- porte e parametri di un plugin installato
@functools.lru_cache(maxsize=None)
def ports(plugin):
    """Le porte del plugin, lette con lilv come fa Ardour (build/lv2render --ports): lista di dict per indice."""
    if not LV2RENDER.exists():
        raise SystemExit("manca build/lv2render (make build/lv2render)")
    r = subprocess.run([str(LV2RENDER), "--ports", uri(plugin)], capture_output=True, text=True, env=lv2_env())
    if r.returncode != 0:
        hint = " (make install-plugins)" if ":" not in plugin else ""
        raise SystemExit(f"plugin {plugin} non trovato{hint}: {r.stderr.strip()}")
    num = lambda s: None if "nan" in s else float(s)  # noqa: E731
    out = []
    for line in r.stdout.splitlines():
        idx, sym, kind, direction, default, lo, hi, name = line.split("\t", 7)
        out.append({"index": int(idx), "symbol": sym, "name": name or sym, "kind": kind, "input": direction == "in",
                    "default": num(default), "min": num(lo), "max": num(hi)})
    return out


def param(plugin, name):
    """Parametro per nome (es. "bpm"): dict con symbol (per lv2render) e which (numero del parametro in Ardour)."""
    controls = [p for p in ports(plugin) if p["kind"] == "control"]
    for which, p in enumerate(controls):
        if p["name"] == name or p["symbol"] == name:
            return dict(p, which=which)
    raise SystemExit(f"{short(plugin)}: parametro '{name}' inesistente. Ci sono: {[p['name'] for p in controls]}")


def lv2render(plugin, sr, frames, out, inp=None, midi=None, params=None, preset=None, in_ch=None, autos=None):
    """Suona un plugin installato senza DAW (tools/lv2render.c). params: {nome: valore}; preset: file .ttl;
    in_ch: canali del file d'ingresso (gli ingressi in piu' hanno silenzio); autos: {nome: file dei punti}."""
    cmd = [str(LV2RENDER), uri(plugin), str(sr), str(frames), str(out)]
    if inp:
        cmd += ["--in", str(inp)]
    if in_ch is not None:
        cmd += ["--in-ch", str(in_ch)]
    for name, path in (autos or {}).items():
        cmd += ["--auto", f"{param(plugin, name)['symbol']}={path}"]
    if inp is None and in_ch is not None:
        raise ValueError("in_ch senza ingresso")
    if midi:
        cmd += ["--midi", str(midi)]
    if preset:
        cmd += ["--preset", str(preset)]
    for name, value in (params or {}).items():
        cmd += ["--set", f"{param(plugin, name)['symbol']}={value}"]
    r = subprocess.run(cmd, capture_output=True, text=True, env=lv2_env())
    if r.returncode != 0:
        raise SystemExit(f"lv2render {short(plugin)}: {r.stderr.strip()[-2000:]}")
