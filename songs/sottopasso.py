"""sottopasso — canzone di prova del giro ripetibile (27/11/2026).

Techno scura a 122 BPM in La minore, ~1:40. Kit, basso sabbioso, voce che dice "su, giù, via".
Diversa da industrial apposta (tempo, tonalita', groove, parole) per verificare che il giro non dipenda
da industrial: `make song NAME=sottopasso`.

Struttura: intro (8) - groove (16) - pausa (8) - finale (16) - fine (2).
"""
import random

from musica import Song

ROOT = 45                                       # La2 (110 Hz)
MINOR = [0, 2, 3, 5, 7, 8, 10]                  # La minore naturale


def deg(d):
    octave, i = divmod(d, 7)
    return ROOT + 12 * octave + MINOR[i]


# riff del basso, 2 battute: (battuta, sedicesimo, durata in sedicesimi, grado)
RIFF = [(0, 0, 2, 0), (0, 3, 1, 0), (0, 6, 2, 2), (0, 10, 2, 4), (0, 13, 1, 3),
        (1, 0, 2, 0), (1, 3, 1, 7), (1, 6, 2, 6), (1, 10, 3, 4)]
PHRASE = [(0, "su"), (4, "giù"), (8, "su"), (10, "giù"), (12, "via")]   # la voce, in sedicesimi


def song():
    s = Song("sottopasso", bpm=122)
    kit = s.track("Kit", "kit")
    bass = s.track("Basso", "synth")
    voce = s.track("Voce", "voice", words={"su": 0.25, "giù": 0.3, "via": 0.45})
    rnd = random.Random(122)

    def groove(bar, hats16=True, ohat=False, clank=False):
        at = lambda st: s.at(bar, st)  # noqa: E731
        for beat in range(4):
            kit.hit("kick", at(beat * 4))
        for st in range(16) if hats16 else (2, 6, 10, 14):
            kit.hit("hat", at(st), 0.85 if st % 2 else 0.5)
        for st in range(16):                           # shaker basso, un po' umano
            kit.hit("shaker", at(st) + rnd.randint(-3, 3) if st else at(st), 0.5 if st % 4 == 2 else 0.25)
        for st in (3, 7, 11, 15):
            kit.hit("ki", at(st), 0.7)
        kit.hit("tu", at(10), 0.8)
        if ohat:
            for st in (2, 6, 10, 14):
                kit.hit("ohat", at(st), 0.6)
        if clank:
            kit.hit("clank", at(4), 0.8)
            kit.hit("clank", at(12), 0.8)

    def riff(bar, cutoff, vel=0.9):
        bass.cutoff(s.at(bar), cutoff)
        for rb, st, dur, d in RIFF:
            if rb == bar % 2:
                bass.play(s.at(bar, st), deg(d), dur * 120 * 0.85, vel)

    def phrase(bar, vel=1.0):
        for st, word in PHRASE:
            voce.say(word, s.at(bar, st), vel)

    kit.reverb(0, False)
    voce.reverb(0, False)
    bass.volume(0, 1.0)

    for bar in s.section("intro", 8):
        groove(bar, hats16=bar >= 4)

    sec = s.section("groove", 16)
    for k, bar in enumerate(sec):
        groove(bar, clank=k >= 8)
        riff(bar, 300 * (2000 / 300) ** (k / 15), 0.55 + 0.35 * min(1, k / 8))   # il filtro si apre piano
        if k % 8 == 0:
            phrase(bar, 0.8)

    sec = s.section("pausa", 8)
    kit.reverb(s.at(sec[0]), True)
    voce.reverb(s.at(sec[0]), True)
    for k, bar in enumerate(sec):
        kit.hit("drone", s.at(bar), 1.0, length=s.at(1) - 10)
        if k % 2 == 0:
            phrase(bar)
        if k < 6:                                       # basso lungo e chiuso
            bass.cutoff(s.at(bar), 400)
            bass.play(s.at(bar), deg(0), 120 * 7, 0.6)
            bass.play(s.at(bar, 8), deg(2 if k % 2 else -1), 120 * 7, 0.5)
        if k == 6:
            kit.hit("riser", s.at(bar), 0.8, length=s.at(2) - 10)
        if k >= 6:                                      # rullata di ki verso il finale
            for st in range(0, 16, 2 if k == 6 else 1):
                kit.hit("ki", s.at(bar, st), 0.3 + 0.6 * ((k - 6) * 16 + st) / 32)

    sec = s.section("finale", 16)
    kit.reverb(s.at(sec[0]), False)
    voce.reverb(s.at(sec[0]), False)
    kit.hit("impact", s.at(sec[0]), 1.0, length=s.at(0, 8))
    for k, bar in enumerate(sec):
        groove(bar, ohat=True, clank=True)
        riff(bar, 2500 if k < 12 else 2500 * (600 / 2500) ** ((k - 11) / 4))
        if k % 4 == 0:
            phrase(bar)

    sec = s.section("fine", 2)
    kit.hit("bam_long", s.at(sec[0]), 1.0, length=s.at(0, 4))
    voce.say("via", s.at(sec[0], 4), 1.0)
    return s
