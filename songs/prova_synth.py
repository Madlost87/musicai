"""prova_synth — prova del giro per il synth con le manopole e il basso acido (27/11/2026). Serve anche da vetrina
da ascoltare, una sezione per suono (`make song NAME=prova_synth` deve dire OK).

24 battute a 120 BPM in Re minore, sezioni da 4:
  - pad: accordi lenti, il filtro si apre e la risonanza cresce;
  - pluck: arpeggio pizzicato;
  - lead: melodia;
  - acido: linea a sedicesimi con scivolate (slide) e accenti (note forti), filtro che si apre, con la cassa;
  - basso: il preset di partenza, che ricalca il basso di sempre;
  - tutti: insieme.
"""
from musica import Song

CHORDS = [[62, 65, 69], [62, 65, 70], [60, 65, 69], [60, 64, 67]]   # Rem, Sib, Fa, Do
ROOTS = [38, 34, 41, 36]
# linea acida di una battuta: (sedicesimo, nota, forza, scivola dalla precedente)
ACID = [(0, 38, 1.0, False), (2, 50, 0.6, False), (3, 48, 0.6, True), (5, 38, 0.6, False), (6, 41, 0.9, False),
        (8, 38, 0.6, False), (10, 53, 1.0, False), (11, 50, 0.6, True), (12, 45, 0.6, False), (14, 43, 0.9, False),
        (15, 41, 0.6, True)]
MELODY = [(0, 74, 6), (6, 72, 2), (8, 69, 4), (12, 70, 4)]          # (sedicesimo, nota, durata in sedicesimi)


def song():
    s = Song("prova_synth", bpm=120)
    pad = s.track("Pad", "synth", preset="pad")
    pluck = s.track("Pluck", "synth", preset="pluck")
    lead = s.track("Lead", "synth", preset="lead")
    acido = s.track("Acido", "acido")
    basso = s.track("Basso", "synth", preset="basso")
    kit = s.track("Kit", "kit")

    def pad_bar(bar, vel=0.6):
        for n in CHORDS[bar % 4]:
            pad.play(s.at(bar), n, s.at(1) - 30, vel)

    def pluck_bar(bar):
        notes = CHORDS[bar % 4] + [CHORDS[bar % 4][0] + 12]
        for k, st in enumerate(range(0, 16, 2)):
            pluck.play(s.at(bar, st), notes[k % 4] + 12, 200, 0.7)

    def lead_bar(bar):
        for st, n, dur in MELODY:
            lead.play(s.at(bar, st), n - (0 if bar % 2 == 0 else 2), dur * 120 - 20, 0.75)

    def acid_bar(bar):
        for st, n, vel, glide in ACID:
            if glide:
                acido.slide(s.at(bar, st), n, 100, vel)
            else:
                acido.play(s.at(bar, st), n, 90, vel)

    def bass_bar(bar):
        root = ROOTS[bar % 4]
        for st in (0, 3, 6, 10, 13):
            basso.play(s.at(bar, st), root + (12 if st == 10 else 0), 200, 0.8)

    def kick_bar(bar):
        for beat in range(4):
            kit.hit("kick", s.at(bar, 4 * beat))

    sec = s.section("pad", 4)
    for k, bar in enumerate(sec):
        pad_bar(bar)
        for beat in range(4):                       # il filtro si apre, la risonanza cresce
            x = (4 * k + beat) / 15
            pad.cutoff(s.at(bar, 4 * beat), 500 * 8 ** x)
            pad.resonance(s.at(bar, 4 * beat), 0.1 + 0.5 * x)
    for bar in s.section("pluck", 4):
        pluck_bar(bar)
    for bar in s.section("lead", 4):
        lead_bar(bar)
    sec = s.section("acido", 4)
    for k, bar in enumerate(sec):
        acid_bar(bar)
        kick_bar(bar)
        for beat in range(4):                       # il filtro dell'acido si apre
            acido.cutoff(s.at(bar, 4 * beat), 250 * 8 ** ((4 * k + beat) / 15))
    for bar in s.section("basso", 4):
        bass_bar(bar)
        kick_bar(bar)
    sec = s.section("tutti", 4)
    pad.cutoff(s.at(sec[0]), 2000)
    pad.resonance(s.at(sec[0]), 0.2)
    acido.cutoff(s.at(sec[0]), 900)
    for bar in sec:
        pad_bar(bar, 0.45)
        pluck_bar(bar)
        lead_bar(bar)
        acid_bar(bar)
        bass_bar(bar)
        kick_bar(bar)
    return s
