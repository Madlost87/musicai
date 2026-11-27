"""I suoni General MIDI della raccolta FluidR3, per gli strumenti "gm" e "gm_drums" della tavolozza.

- Suoni (banco 0, 128): per nome come nel file .sf2 ("Strings", "Warm Pad"), per alias italiano (sotto) o per
  numero 0-127. I nomi si leggono dal file, quindi l'elenco e' sempre quello vero.
- Batterie (banco 128, 31 kit): per nome del kit ("TR-808", "Standard"), alias o numero.
- Colpi di batteria: mappa General MIDI (note 35-81) con nomi italiani. kick, snare, hat e ohat valgono come alias,
  cosi' hit("kick") va bene sia per il kit industrial sia per le batterie General MIDI.
Elenco con i numeri: `uv run tools/catalogo_gm.py --elenco`; da ascoltare: `make catalogo-gm`.
"""
import difflib
import re
import struct
from functools import lru_cache
from pathlib import Path

from .instruments import FLUIDR3

# alias italiani -> numero General MIDI (FluidR3 segue la numerazione General MIDI)
ALIASES = {
    "pianoforte": 0, "pianoforte brillante": 1, "piano elettrico": 4, "rhodes": 4, "clavicembalo": 6, "clavinet": 7,
    "celesta": 8, "glockenspiel": 9, "carillon": 10, "vibrafono": 11, "marimba": 12, "xilofono": 13,
    "campane": 14, "campane tubolari": 14,
    "organo": 16, "organo percussivo": 17, "organo rock": 18, "organo da chiesa": 19, "fisarmonica": 21,
    "armonica": 22, "bandoneon": 23,
    "chitarra classica": 24, "chitarra nylon": 24, "chitarra acustica": 25, "chitarra jazz": 26,
    "chitarra elettrica": 27, "chitarra pulita": 27, "chitarra stoppata": 28, "chitarra overdrive": 29,
    "chitarra distorta": 30, "armonici di chitarra": 31,
    "contrabbasso jazz": 32, "basso elettrico": 33, "basso a plettro": 34, "basso fretless": 35, "basso slap": 36,
    "synth bass": 38, "synth bass 2": 39,
    "violino": 40, "viola": 41, "violoncello": 42, "contrabbasso": 43, "archi tremolo": 44, "pizzicato": 45,
    "arpa": 46, "timpani": 47,
    "archi": 48, "archi lenti": 49, "archi synth": 50, "coro": 52, "coro ah": 52, "coro uh": 53, "voce synth": 54,
    "orchestra hit": 55,
    "tromba": 56, "trombone": 57, "tuba": 58, "tromba con sordina": 59, "corni": 60, "ottoni": 61,
    "ottoni synth": 62,
    "sax soprano": 64, "sax contralto": 65, "sax tenore": 66, "sax baritono": 67, "oboe": 68, "corno inglese": 69,
    "fagotto": 70, "clarinetto": 71,
    "ottavino": 72, "flauto": 73, "flauto dolce": 74, "flauto di pan": 75, "shakuhachi": 77, "fischio": 78,
    "ocarina": 79,
    "lead quadra": 80, "lead sega": 81,
    "pad new age": 88, "pad caldo": 89, "polysynth": 90, "pad coro": 91, "pad vetro": 92, "pad metallico": 93,
    "pad alone": 94, "pad sweep": 95,
    "pioggia": 96, "colonna sonora": 97, "cristallo": 98, "atmosfera": 99,
    "sitar": 104, "banjo": 105, "shamisen": 106, "koto": 107, "kalimba": 108, "cornamusa": 109,
    "steel drum": 114, "woodblock": 115, "taiko": 116, "piatto al contrario": 119,
    "respiro": 121, "mare": 122, "uccelli": 123, "telefono": 124, "elicottero": 125, "applausi": 126,
}
KIT_ALIASES = {"standard": 0, "stanza": 8, "room": 8, "power": 16, "elettronica": 24, "electronic": 24, "808": 25,
               "jazz": 32, "spazzole": 40, "brush": 40, "orchestra": 48}
# batteria General MIDI: nome -> nota
DRUMS = {
    "cassa 2": 35, "cassa": 36, "bacchetta": 37, "rullante": 38, "clap": 39, "rullante 2": 40, "tom basso 2": 41,
    "charleston": 42, "tom basso": 43, "charleston pedale": 44, "tom medio basso": 45, "charleston aperto": 46,
    "tom medio": 47, "tom medio alto": 48, "crash": 49, "tom alto": 50, "ride": 51, "piatto cinese": 52,
    "campana ride": 53, "tamburello": 54, "splash": 55, "campanaccio": 56, "crash 2": 57, "vibraslap": 58,
    "ride 2": 59, "bongo alto": 60, "bongo basso": 61, "conga muta": 62, "conga alta": 63, "conga bassa": 64,
    "timbales alto": 65, "timbales basso": 66, "agogo alto": 67, "agogo basso": 68, "cabasa": 69, "maracas": 70,
    "fischietto corto": 71, "fischietto lungo": 72, "guiro corto": 73, "guiro lungo": 74, "claves": 75,
    "woodblock alto": 76, "woodblock basso": 77, "cuica muta": 78, "cuica aperta": 79, "triangolo muto": 80,
    "triangolo aperto": 81,
    # alias inglesi, gli stessi nomi del kit industrial
    "kick": 36, "rim": 37, "snare": 38, "hat": 42, "pedal hat": 44, "ohat": 46, "cowbell": 56, "tambourine": 54,
}


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


@lru_cache(maxsize=None)
def presets(path=str(FLUIDR3)):
    """(banco, programma, nome) di ogni suono del file .sf2: legge solo l'indice (pdta/phdr), non i campioni."""
    if not Path(path).exists():
        raise SystemExit(f"manca {path} (FluidR3: sudo pacman -S soundfont-fluid)")
    with open(path, "rb") as f:
        riff, _, kind = struct.unpack("<4sI4s", f.read(12))
        if riff != b"RIFF" or kind != b"sfbk":
            raise SystemExit(f"{path}: non e' un file .sf2")
        while (head := f.read(8)) and len(head) == 8:
            cid, size = struct.unpack("<4sI", head)
            if cid == b"LIST" and f.read(4) == b"pdta":
                body, pos = f.read(size - 4), 0
                while pos + 8 <= len(body):
                    sid, ssize = struct.unpack("<4sI", body[pos:pos + 8])
                    if sid == b"phdr":
                        recs = [struct.unpack("<20sHH", body[pos + 8 + k:pos + 8 + k + 24])
                                for k in range(0, ssize - 38, 38)]          # l'ultimo record e' "EOP"
                        return tuple(sorted((b, p, n.split(b"\0")[0].decode("latin1").strip()) for n, p, b in recs))
                    pos += 8 + ssize + (ssize & 1)
                break
            f.seek(size - (4 if cid == b"LIST" else 0) + (size & 1), 1)
    raise SystemExit(f"{path}: elenco dei suoni non trovato")


def sounds():
    """{programma: nome} dei 128 suoni (banco 0)."""
    return {p: n for b, p, n in presets() if b == 0}


def kits():
    """{programma: nome} delle batterie (banco 128)."""
    return {p: n for b, p, n in presets() if b == 128}


def _lookup(what, value, names, aliases, top):
    if isinstance(value, int):
        if value not in names:
            raise ValueError(f"{what} {value} non c'e' in FluidR3 (ci sono: {min(names)}-{max(names)})")
        return value
    key = _norm(value)
    table = {_norm(k): v for k, v in aliases.items()} | {_norm(n): p for p, n in names.items()}
    if key in table:
        return table[key]
    near = difflib.get_close_matches(str(value).lower(), [*aliases, *names.values()], n=5, cutoff=0.5)
    raise ValueError(f"{what} '{value}' sconosciuto" + (f". Forse: {', '.join(near)}" if near else "")
                     + f" (elenco: uv run tools/catalogo_gm.py --elenco; {top})")


def program(sound):
    """Numero del suono (0-127) da nome di FluidR3, alias italiano o numero."""
    return _lookup("suono", sound, sounds(), ALIASES, "suoni del banco 0")


def kit(name):
    """Numero della batteria da nome del kit, alias o numero."""
    return _lookup("batteria", name, kits(), KIT_ALIASES, "batterie del banco 128")


def drum(name):
    """Nota MIDI di un colpo della batteria General MIDI."""
    if isinstance(name, int):
        return name
    table = {_norm(k): v for k, v in DRUMS.items()}
    if _norm(name) in table:
        return table[_norm(name)]
    near = difflib.get_close_matches(str(name).lower(), list(DRUMS), n=5, cutoff=0.5)
    raise ValueError(f"colpo '{name}' sconosciuto" + (f". Forse: {', '.join(near)}" if near else ""))


def aliases_of(prog, kit_=False):
    """Gli alias italiani di un suono (o di una batteria), per gli elenchi."""
    return [a for a, p in (KIT_ALIASES if kit_ else ALIASES).items() if p == prog]
