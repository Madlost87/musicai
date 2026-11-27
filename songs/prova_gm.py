"""prova_gm — prova del giro per gli strumenti General MIDI (27/11/2026). Non e' una canzone da ascoltare:
verifica i suoni scelti per alias, per nome e per numero, una batteria che cambia kit, un suono che cambia a
meta' traccia e il cambio di programma ripetuto a ogni sezione (`make song NAME=prova_gm` deve dire OK).

12 battute a 120 BPM in Re minore, tre sezioni da 4: archi, pad (a "c" diventa coro), chitarra, basso, ottoni
(solo in "c"), batteria TR-808 che a "b" passa alla Standard.
"""
from musica import Song

CHORDS = [[62, 65, 69], [62, 65, 70], [60, 65, 69], [60, 64, 67]]   # Rem, Sib, Fa, Do
ROOTS = [38, 34, 41, 36]


def song():
    s = Song("prova_gm", bpm=120)
    archi = s.track("Archi", "gm", sound="archi")                 # alias italiano
    pad = s.track("Pad", "gm", sound="Warm Pad")                  # nome come in FluidR3
    chitarra = s.track("Chitarra", "gm", sound=25)                # numero (chitarra acustica)
    basso = s.track("Basso", "gm", sound="basso elettrico")
    ottoni = s.track("Ottoni", "gm", sound="ottoni")
    bat = s.track("Batteria", "gm_drums", kit="TR-808")

    for name in ("a", "b", "c"):
        sec = s.section(name, 4)
        if name == "b":
            bat.switch(s.at(sec[0]), "Standard")
        if name == "c":
            pad.switch(s.at(sec[0]), "pad coro")
        for bar in sec:
            chord, root = CHORDS[bar % 4], ROOTS[bar % 4]
            for n in chord:
                archi.play(s.at(bar), n - 12, s.at(1) - 20, 0.6)
                pad.play(s.at(bar), n, s.at(1) - 20, 0.5)
            for k, st in enumerate(range(0, 16, 2)):                 # chitarra arpeggiata a crome
                chitarra.play(s.at(bar, st), (chord + [chord[0] + 12])[k % 4], 220, 0.6)
            for beat in range(4):
                basso.play(s.at(bar, beat * 4), root, 400, 0.8)
            if name == "c":
                for st in (0, 6, 12):
                    for n in chord:
                        ottoni.play(s.at(bar, st), n, 200, 0.7)
            for st in (0, 8):
                bat.hit("cassa", s.at(bar, st))
            for st in (4, 12):
                bat.hit("rullante", s.at(bar, st), 0.8)
            for st in range(0, 16, 2):
                bat.hit("charleston", s.at(bar, st), 0.6)
    return s
