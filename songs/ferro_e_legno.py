"""ferro_e_legno — il ferro (i nostri suoni: kit industrial, basso synth, voce) e il legno (il pianoforte di
Ardour: ACE Fluid Synth con la raccolta FluidR3). Prima canzone che mescola i due mondi (27/11/2026).

Techno malinconica a 120 BPM in Re minore, ~2 minuti, sul giro Re minore - Si bemolle - Fa - Do
(un accordo per battuta). Voce: "ferro ... legno".

Struttura: piano (8, il pianoforte da solo) - entrata (8, arrivano batteria e basso) - groove (16, tutto,
pianoforte a contrattempo) - pausa (8, pianoforte e voce nel riverbero) - finale (16, pianoforte pieno) - fine (2).
Volume nel tempo: la batteria entra crescendo, la cassa "schiaccia" il basso (-6 dB), fade-out finale di 2 battute.
"""
import random

from musica import Song

ROOT = 38                                       # Re2 (73 Hz)
MINOR = [0, 2, 3, 5, 7, 8, 10]                  # Re minore naturale


def deg(d):
    octave, i = divmod(d, 7)
    return ROOT + 12 * octave + MINOR[i]


# il giro, un accordo per battuta: (grado della radice per il basso, mano destra, mano sinistra del pianoforte)
CHORDS = [
    (0, [62, 65, 69], [38, 50]),                # Re minore: Re Fa La
    (-2, [62, 65, 70], [34, 46]),               # Si bemolle: Re Fa Sib
    (2, [60, 65, 69], [41, 53]),                # Fa: Do Fa La
    (-1, [60, 64, 67], [36, 48]),               # Do: Do Mi Sol
]
RIFF = [(0, 2, 0), (3, 1, 0), (6, 2, 4), (10, 2, 7), (13, 1, 2)]   # basso: (sedicesimo, durata, grado sulla radice)
ARP = [0, 1, 2, 3, 2, 1, 0, 1]                  # arpeggio a crome sulle note dell'accordo (+ l'ottava)


def song():
    s = Song("ferro_e_legno", bpm=120)
    kit = s.track("Kit", "kit")
    bass = s.track("Basso", "synth")
    voce = s.track("Voce", "voice", words={"ferro": 0.4, "legno": 0.45})
    piano = s.track("Piano", "piano", plugin={"level": -4})     # dB: appena sotto la batteria nel groove
    rnd = random.Random(120)

    def chord(bar):
        return CHORDS[bar % 4]

    # ---------------------------------------------------------------- pianoforte
    def arpeggio(bar, vel, up=0, left=True):
        """Accordo arpeggiato a crome, col pedale (cambiato a ogni battuta)."""
        _, right, low = chord(bar)
        tones = [n + up for n in right] + [right[0] + 12 + up]
        piano.pedal(s.at(bar) + 10, True)
        if left:
            for n in low:
                piano.play(s.at(bar), n, s.at(1) - 40, vel * 0.9)
        for i, k in enumerate(ARP):
            t = s.at(bar, 2 * i) + (rnd.randint(-6, 6) if i else 0)
            piano.play(t, tones[k], 2 * 120 * 0.9, vel * (1.0 if i % 2 == 0 else 0.85))
        piano.pedal(s.at(bar + 1) - 20, False)

    def stabs(bar, vel):
        """Accordi corti sulle crome in levare, come un pianoforte house."""
        _, right, _ = chord(bar)
        for st in (2, 6, 10, 14):
            for n in right:
                piano.play(s.at(bar, st), n, 120 * 1.2, vel * (1.0 if st in (6, 14) else 0.85))

    def blocks(bar, vel):
        """Accordi pieni (con l'ottava sopra e la radice sotto), ritmo 3+3+2."""
        _, right, low = chord(bar)
        for st, dur in ((0, 5), (6, 5), (12, 3)):
            v = vel if st == 0 else vel * 0.85
            for n in right + [right[0] + 12]:
                piano.play(s.at(bar, st), n, 120 * dur * 0.9, v)
            piano.play(s.at(bar, st), low[1], 120 * dur * 0.9, v * 0.8)

    # ---------------------------------------------------------------- i nostri suoni
    def groove(bar, full=True, ohat=False):
        at = lambda st: s.at(bar, st)  # noqa: E731
        for beat in range(4):
            kit.hit("kick", at(beat * 4))
        for st in (2, 6, 10, 14):
            kit.hit("hat", at(st), 0.8)
        if full:
            for st in range(16):
                if st % 4:
                    kit.hit("shaker", at(st) + rnd.randint(-3, 3), 0.45 if st % 2 == 0 else 0.3)
            kit.hit("clank", at(4), 0.7)
            kit.hit("clank", at(12), 0.7)
            kit.hit("tu", at(10), 0.75)
            for st in (7, 15):
                kit.hit("ki", at(st), 0.6)
        if ohat:
            for st in (2, 10):
                kit.hit("ohat", at(st), 0.5)

    def riff(bar, cutoff, vel=0.85):
        root = chord(bar)[0]
        bass.cutoff(s.at(bar), cutoff)
        for st, dur, rel in RIFF:
            bass.play(s.at(bar, st), deg(root + rel), dur * 120 * 0.85, vel)

    def phrase(bar, vel=1.0):
        voce.say("ferro", s.at(bar, 0), vel)
        voce.say("legno", s.at(bar, 8), vel)

    kit.reverb(0, False)
    voce.reverb(0, False)
    bass.volume(0, 1.0)

    # piano: il pianoforte da solo; a meta' un bordone lontano
    for k, bar in enumerate(s.section("piano", 8)):
        arpeggio(bar, 0.45 + 0.02 * k)
        if k == 4:
            kit.hit("drone", s.at(bar), 0.5, length=s.at(4) - 10)

    # entrata: cassa e charleston che crescono da -14 dB in 4 battute, poi il resto della batteria e il basso;
    # il pianoforte passa agli accordi
    sec = s.section("entrata", 8)
    kit.fader(0, 0)
    kit.fader(s.at(sec[0], -1), 0)
    kit.fade(s.at(sec[0]), s.at(sec[4]), -14, 0)
    for k, bar in enumerate(sec):
        groove(bar, full=k >= 4)
        if k < 4:
            arpeggio(bar, 0.5, left=False)
        else:
            stabs(bar, 0.55)
            riff(bar, 300 + 100 * (k - 4), 0.6)
        if k == 0:
            phrase(bar, 0.8)

    # groove: tutto; il filtro del basso si apre piano, la voce ogni 4 battute
    for k, bar in enumerate(s.section("groove", 16)):
        groove(bar, ohat=k >= 8)
        stabs(bar, 0.55 + 0.15 * min(1, k / 8))
        riff(bar, 600 * (2500 / 600) ** (k / 15), 0.65 + 0.25 * min(1, k / 8))
        if k % 4 == 0:
            phrase(bar, 0.85)

    # pausa: via la batteria; pianoforte arpeggiato un'ottava sopra, voce nel riverbero grande, poi la risalita
    sec = s.section("pausa", 8)
    kit.reverb(s.at(sec[0]), True)
    voce.reverb(s.at(sec[0]), True)
    for k, bar in enumerate(sec):
        if k % 4 == 0:
            kit.hit("drone", s.at(bar), 0.9, length=s.at(4) - 10)
        arpeggio(bar, 0.5, up=12 if k < 6 else 0, left=k >= 6)
        if k % 2 == 0:
            phrase(bar)
        if k < 6:                                       # basso lungo e chiuso
            bass.cutoff(s.at(bar), 350)
            bass.play(s.at(bar), deg(chord(bar)[0]), 120 * 15, 0.55)
        if k == 6:
            kit.hit("riser", s.at(bar), 0.8, length=s.at(2) - 10)
        if k >= 6:                                      # rullata di ki verso il finale
            for st in range(0, 16, 2 if k == 6 else 1):
                kit.hit("ki", s.at(bar, st), 0.3 + 0.6 * ((k - 6) * 16 + st) / 32)

    # finale: tutto, pianoforte pieno; il filtro del basso si richiude nelle ultime 4 battute
    sec = s.section("finale", 16)
    kit.reverb(s.at(sec[0]), False)
    voce.reverb(s.at(sec[0]), False)
    kit.hit("impact", s.at(sec[0]), 1.0, length=s.at(0, 8))
    for k, bar in enumerate(sec):
        groove(bar, ohat=True)
        blocks(bar, 0.75)
        riff(bar, 2500 if k < 12 else 2500 * (500 / 2500) ** ((k - 11) / 4))
        if k % 4 == 0:
            phrase(bar)

    # fine: l'ultimo Re minore lasciato suonare col pedale
    sec = s.section("fine", 2)
    kit.hit("bam_long", s.at(sec[0]), 1.0, length=s.at(0, 4))
    piano.pedal(s.at(sec[0]) + 10, True)
    for n in (38, 50, 62, 65, 69, 74):
        piano.play(s.at(sec[0]), n, s.at(2) - 30, 0.75)
    voce.say("legno", s.at(sec[0], 4), 1.0)
    piano.pedal(s.at(sec[0] + 2) - 10, False)

    bass.duck(kit, "kick", db=-6, release=0.18)       # la cassa "schiaccia" il basso a ogni colpo
    s.fade_out(2)                                     # l'ultimo accordo sfuma fino al silenzio
    return s
