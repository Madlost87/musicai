"""La partitura di una canzone: tracce, note, controlli MIDI, sezioni.

I tempi sono in tick MIDI (480 per quarto): la canzone usa battute e sedicesimi (Song.at), qui diventano tick.
Cosi' il file MIDI, il render e la sessione Ardour suonano esattamente gli stessi istanti.

Esempio (vedi songs/):
    s = Song("prova", bpm=122)
    kit = s.track("Kit", "kit")
    for bar in s.section("intro", 8):
        for beat in range(4):
            kit.hit("kick", s.at(bar, beat * 4))
"""
import math
import unicodedata
from dataclasses import dataclass, field

from . import gm
from .instruments import EFFECTS, PALETTE

PPQ = 480                    # tick per quarto
STEP = PPQ // 4              # un sedicesimo

# mappa note del kit (docs/note-map.md): compatta in 36..51, i 16 pad di un Drum Rack di Ableton
KIT = {"kick": 36, "tu": 37, "ki": 38, "bam": 39, "clank": 40, "impact": 41, "hat": 42, "shaker": 43,
       "riser": 45, "ohat": 46, "drone": 47, "bam_long": 51}
VOICE_BASE = 48              # prima parola della voce sulla nota 48, poi 49, 50, ...
INSTRUMENTS = ("kit", "synth", "voice", "piano", "gm", "gm_drums", "acido")
SLIDE_OVERLAP = 10           # tick: di quanto la nota prima si allunga dentro quella che ci scivola (Track.slide)
DRUM_CHANNEL = 9             # il canale 10 del MIDI: kit industrial e batterie General MIDI
SILENCE_DB = -90.0           # silenzio, per le automazioni di volume (guadagno 0)


@dataclass
class Note:
    tick: int
    length: int
    pitch: int
    vel: float               # 0..1: nel plugin ampiezza = velocity / 127


@dataclass
class CC:
    tick: int
    number: int
    value: int


@dataclass
class Duck:
    source: str              # traccia che comanda (es. "Kit")
    pitch: int               # nota dei colpi che la abbassano (es. la cassa, 36)
    db: float                # di quanto si abbassa a ogni colpo (negativo)
    release: float           # secondi per tornare su


@dataclass
class Track:
    name: str
    instrument: str          # "kit", "synth", "voice", "piano", "gm", "gm_drums", "acido" (musica/instruments.py)
    channel: int
    words: dict = field(default_factory=dict)          # solo voce: parola -> durata massima in secondi
    plugin_params: dict = field(default_factory=dict)  # parametri dello strumento per nome (es. {"level": 0.8})
    fx_params: dict = field(default_factory=dict)      # parametri dell'effetto per nome
    notes: list = field(default_factory=list)
    ccs: list = field(default_factory=list)
    fader_points: list = field(default_factory=list)   # volume nel tempo (automazione del fader): (tick, dB)
    ducks: list = field(default_factory=list)          # si abbassa a ogni colpo di un'altra traccia (Duck)
    programs: list = field(default_factory=list)       # gm, gm_drums: suono (programma MIDI) da qui: (tick, numero)
    pan_points: list = field(default_factory=list)     # posizione nel tempo, -1 sinistra .. +1 destra: (tick, pos)
    preset: str = None                                 # synth: "basso", "pad", "lead", "pluck" (industrial_synth2)
    effects: list = field(default_factory=list)        # effetti dopo lo strumento: [(nome, {parametro: valore})]
    effect_points: dict = field(default_factory=dict)  # manopole nel tempo: {(effetto, parametro): [(tick, valore)]}

    # ---------------------------------------------------------------- base
    def note(self, tick, pitch, length, vel=1.0):
        tick, length = int(round(tick)), max(1, int(round(length)))
        if tick < 0:
            raise ValueError(f"{self.name}: nota prima dell'inizio ({tick})")
        if not 0 <= pitch <= 127:
            raise ValueError(f"{self.name}: nota MIDI fuori scala ({pitch})")
        if not 0 < vel <= 1:
            raise ValueError(f"{self.name}: velocity {vel} fuori da 0..1")
        self.notes.append(Note(tick, length, int(pitch), float(vel)))

    def cc(self, tick, number, value):
        self.ccs.append(CC(int(round(tick)), int(number), max(0, min(127, int(round(value))))))

    # ---------------------------------------------------------------- aiuti per strumento
    def hit(self, sound, tick, vel=1.0, length=STEP):
        """Kit e batterie General MIDI: un colpo per nome (KIT, oppure gm.DRUMS: "cassa", "rullante", ...)."""
        if self.instrument == "kit":
            self.note(tick, KIT[sound], length, vel)
        elif self.instrument == "gm_drums":
            self.note(tick, gm.drum(sound), length, vel)
        else:
            raise ValueError(f"{self.name}: hit() e' per il kit e le batterie (gm_drums)")

    def switch(self, tick, sound):
        """gm e gm_drums: da qui la traccia suona con un altro suono (o un'altra batteria)."""
        if self.instrument not in ("gm", "gm_drums"):
            raise ValueError(f"{self.name}: switch() e' per gli strumenti gm e gm_drums")
        self.programs.append((int(round(tick)), gm.kit(sound) if self.instrument == "gm_drums" else gm.program(sound)))

    def say(self, word, tick, vel=1.0, length=2 * STEP):
        """Voce: una parola tra quelle dichiarate in Song.track(..., words=...)."""
        if word not in self.words:
            raise ValueError(f"{self.name}: parola '{word}' non dichiarata (words={list(self.words)})")
        self.note(tick, VOICE_BASE + list(self.words).index(word), length, vel)

    def play(self, tick, pitch, length, vel=1.0):
        """Synth e piano: una nota."""
        self.note(tick, pitch, length, vel)

    def resonance(self, tick, value):
        """Synth con preset e acido: risonanza del filtro (CC71, 0..1)."""
        self.cc(tick, 71, 127 * value)

    def slide(self, tick, pitch, length, vel=1.0):
        """Acido: la nota scivola dalla precedente invece di ripartire. La precedente (l'ultima cominciata prima)
        si allunga fin dentro questa: sul plugin a una voce sono note legate, e l'altezza ci scivola sopra."""
        if self.instrument != "acido":
            raise ValueError(f"{self.name}: slide() e' per l'acido")
        tick = int(round(tick))
        prev = max((n for n in self.notes if n.tick < tick), key=lambda n: n.tick, default=None)
        if prev is None:
            raise ValueError(f"{self.name}: slide() senza una nota prima")
        if prev.pitch == pitch:                          # stessa nota: e' solo una legatura
            prev.length = max(prev.length, tick + int(round(length)) - prev.tick)
            return
        prev.length = max(prev.length, tick - prev.tick + SLIDE_OVERLAP)
        self.note(tick, pitch, length, vel)

    def pedal(self, tick, down=True):
        """Piano: pedale di risonanza (CC64). Giu': le note continuano a suonare anche dopo il tasto."""
        self.cc(tick, 64, 127 if down else 0)

    def cutoff(self, tick, hz):
        """Synth: filtro (CC74, scala logaritmica 100 Hz .. 8 kHz)."""
        hz = max(100.0, min(8000.0, hz))
        self.cc(tick, 74, 127 * math.log(hz / 100) / math.log(80))

    def volume(self, tick, value):
        """Synth e piano: volume della traccia (CC7, 0..1)."""
        self.cc(tick, 7, 127 * value)

    def reverb(self, tick, breakdown):
        """Kit e voce: riverbero normale o grande da breakdown (CC91)."""
        self.cc(tick, 91, 127 if breakdown else 0)

    # ---------------------------------------------------------------- volume nel tempo (fader, ogni traccia)
    # Non sono note MIDI: diventano l'automazione del fader della traccia in Ardour (musica/automation.py).
    def fader(self, tick, db):
        """Volume della traccia in dB da questo punto (0 = com'e'); tra due punti cambia gradualmente."""
        self.fader_points.append((int(round(tick)), float(db)))

    def fade(self, start, end, from_db, to_db):
        """Volume che va da from_db a to_db tra start e end (tick): entrate e uscite graduali di una traccia."""
        self.fader(start, from_db)
        self.fader(end, to_db)

    # ---------------------------------------------------------------- pan (ogni traccia)
    # Il pan di Ardour sulle nostre tracce (stereo verso il master stereo) e' un bilanciamento: verso sinistra il
    # canale destro si abbassa (a -1 resta solo il sinistro), verso destra il contrario; al centro non cambia
    # niente. Per i suoni quasi mono e' come spostarli. Diventa automazione del pan in Ardour (musica/automation.py).
    def pan(self, tick, pos):
        """Posizione da questo punto: -1 sinistra, 0 centro, +1 destra; tra due punti si sposta gradualmente."""
        if not -1.0 <= pos <= 1.0:
            raise ValueError(f"{self.name}: pan {pos} fuori da -1..+1")
        self.pan_points.append((int(round(tick)), float(pos)))

    def pan_move(self, start, end, from_pos, to_pos):
        """Si sposta da from_pos a to_pos tra start e end (tick): un suono che passa da una parte all'altra."""
        self.pan(start, from_pos)
        self.pan(end, to_pos)

    # ---------------------------------------------------------------- effetti nel tempo (ogni traccia)
    # Una manopola di un effetto della traccia (Song.track(..., effects=...)) che cambia: diventa automazione
    # della manopola del plugin in Ardour. Parametri: alias italiani o nomi del plugin, nelle sue unita'.
    def effect(self, name, param, tick, value):
        """Valore di una manopola dell'effetto `name` da questo punto; tra due punti cambia gradualmente."""
        if name not in [e for e, _ in self.effects]:
            raise ValueError(f"{self.name}: l'effetto '{name}' non c'e' sulla traccia ({[e for e, _ in self.effects]})")
        self.effect_points.setdefault((name, param), []).append((int(round(tick)), float(value)))

    def effect_move(self, name, param, start, end, from_value, to_value):
        """La manopola va da from_value a to_value tra start e end (tick): es. il riverbero che cresce."""
        self.effect(name, param, start, from_value)
        self.effect(name, param, end, to_value)

    def duck(self, source, sound="kick", db=-6.0, release=0.18):
        """Si abbassa di `db` a ogni colpo di `sound` della traccia `source` e risale in `release` secondi: la cassa
        che "schiaccia" il basso. Come un sidechain, ma calcolato dalla partitura (uguale nel render e in Ardour)."""
        pitch = KIT[sound] if isinstance(sound, str) else int(sound)
        self.ducks.append(Duck(source.name, pitch, float(db), float(release)))


class Song:
    def __init__(self, name, bpm, beats_per_bar=4):
        if not name.isidentifier() or name != name.lower():
            raise ValueError("nome della canzone: minuscole, cifre e _ (diventa nome di file e di plugin)")
        self.name, self.bpm, self.beats_per_bar = name, float(bpm), beats_per_bar
        self.tracks, self.sections = [], []     # sezioni: (nome, battuta d'inizio, battute)
        self.fades = {}                         # fade del pezzo intero (sul master): "in"/"out" -> battute
        self._bar = 0

    # ---------------------------------------------------------------- struttura
    def track(self, name, instrument, words=None, plugin=None, fx=None, sound=None, kit=None, pan=None, preset=None,
              effects=None):
        """Nuova traccia. gm: sound= nome, alias italiano o numero del suono (musica/gm.py);
        gm_drums: kit= nome o numero della batteria (se manca: Standard). pan= posizione fissa (-1 .. +1).
        synth: preset= "basso", "pad", "lead", "pluck" (il synth con le manopole; senza: il basso di sempre).
        effects= effetti dopo lo strumento, in ordine: "sala" oppure ("sala", {"riverbero": 30}) (instruments.EFFECTS)."""
        chain = []
        for e in effects or []:
            ename, eparams = (e, {}) if isinstance(e, str) else (e[0], dict(e[1]))
            if ename not in EFFECTS:
                raise ValueError(f"traccia '{name}': effetto '{ename}' sconosciuto (ci sono: {list(EFFECTS)})")
            if ename in [c for c, _ in chain]:
                raise ValueError(f"traccia '{name}': l'effetto '{ename}' c'e' gia'")
            chain.append((ename, eparams))
        if instrument not in INSTRUMENTS:
            raise ValueError(f"strumento '{instrument}' sconosciuto: {INSTRUMENTS}")
        presets = PALETTE[instrument].get("presets", {})
        if preset is not None and preset not in presets:
            raise ValueError(f"traccia '{name}': preset '{preset}' sconosciuto per {instrument} (ci sono: {list(presets)})")
        if any(t.name == name for t in self.tracks):
            raise ValueError(f"traccia '{name}' gia' presente")
        if instrument == "voice":
            if not words:
                raise ValueError("la voce vuole words={parola: secondi massimi, ...}")
            if any(t.instrument == "voice" for t in self.tracks):
                raise ValueError("una sola traccia voce per canzone (un plugin voce per canzone)")
        if instrument == "gm":
            if sound is None or kit is not None:
                raise ValueError(f"traccia '{name}': gm vuole sound=... (nome, alias italiano o numero)")
            programs = [(0, gm.program(sound))]
        elif instrument == "gm_drums":
            if sound is not None:
                raise ValueError(f"traccia '{name}': per gm_drums la batteria si sceglie con kit=...")
            programs = [(0, gm.kit(kit if kit is not None else 0))]
        else:
            if sound is not None or kit is not None:
                raise ValueError(f"traccia '{name}': sound= e kit= sono per gli strumenti gm e gm_drums")
            programs = []
        drums = ("kit", "gm_drums")
        n = len([t for t in self.tracks if t.instrument not in drums])
        channel = DRUM_CHANNEL if instrument in drums else n + (n >= DRUM_CHANNEL)
        t = Track(name, instrument, channel, dict(words or {}), dict(plugin or {}), dict(fx or {}))
        t.programs = programs
        t.preset = preset
        t.effects = chain
        if pan:
            t.pan(0, pan)
        self.tracks.append(t)
        return t

    def section(self, name, bars):
        """Prossima sezione di `bars` battute; restituisce i numeri di battuta (da 0) da percorrere."""
        start = self._bar
        self.sections.append((name, start, bars))
        self._bar += bars
        return range(start, start + bars)

    def fade_in(self, bars):
        """Il pezzo intero parte piano e arriva al volume pieno in `bars` battute (automazione del master)."""
        self.fades["in"] = bars

    def fade_out(self, bars):
        """Il pezzo intero sfuma nelle ultime `bars` battute, fino al silenzio (code comprese)."""
        self.fades["out"] = bars

    def at(self, bar, step=0.0):
        """Tick all'inizio della battuta `bar` piu' `step` sedicesimi (anche frazionari)."""
        return (bar * self.beats_per_bar * 4 + step) * STEP

    # ---------------------------------------------------------------- misure
    @property
    def bars(self):
        return self._bar

    @property
    def end_tick(self):
        return self.at(self.bars)

    def seconds(self, tick):
        return tick / PPQ * 60.0 / self.bpm

    @property
    def length_seconds(self):
        last = max([n.tick + n.length for t in self.tracks for n in t.notes] + [self.end_tick])
        return self.seconds(last)

    def check(self):
        """Controlli prima di suonare: sezioni, tracce non vuote, note dentro la canzone."""
        if not self.sections:
            raise ValueError("nessuna sezione: usa song.section(nome, battute)")
        if not self.tracks:
            raise ValueError("nessuna traccia")
        for t in self.tracks:
            if not t.notes:
                raise ValueError(f"traccia '{t.name}' senza note")
            last = max(n.tick for n in t.notes)
            if last >= self.end_tick:
                raise ValueError(f"traccia '{t.name}': nota dopo la fine delle sezioni")
            for d in t.ducks:
                if d.source == t.name or d.source not in {u.name for u in self.tracks}:
                    raise ValueError(f"traccia '{t.name}': duck da una traccia che non c'e' ({d.source})")
        if sum(self.fades.values()) > self.bars:
            raise ValueError("fade_in + fade_out piu' lunghi del pezzo")
        return self


def slug(word):
    """Parola -> nome di file (giu' -> giu)."""
    s = unicodedata.normalize("NFKD", word).encode("ascii", "ignore").decode()
    return "".join(c for c in s.lower() if c.isalnum()) or "parola"
