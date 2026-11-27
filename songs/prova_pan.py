"""prova_pan — prova del giro per il pan (27/11/2026). Non e' una canzone da ascoltare: verifica posizioni fisse
e movimenti nel render e in Ardour, con il confronto canale per canale (`make song NAME=prova_pan` deve dire OK).

12 battute a 120 BPM in Re minore, tre sezioni da 4: pad a sinistra (-0.6), chitarra a destra (+0.7), batteria
industrial un po' a sinistra (-0.3), basso al centro, charleston General MIDI che va da sinistra a destra in "b" e
torna in "c".
"""
from musica import Song

CHORDS = [[62, 65, 69], [62, 65, 70], [60, 65, 69], [60, 64, 67]]   # Rem, Sib, Fa, Do
ROOTS = [38, 34, 41, 36]


def song():
    s = Song("prova_pan", bpm=120)
    pad = s.track("Pad", "gm", sound="pad caldo", pan=-0.6)
    chitarra = s.track("Chitarra", "gm", sound="chitarra acustica", pan=0.7)
    kit = s.track("Kit", "kit", pan=-0.3)
    basso = s.track("Basso", "synth")
    hat = s.track("Charleston", "gm_drums", kit="Standard")

    basso.volume(0, 1.0)
    for name in ("a", "b", "c"):
        for bar in s.section(name, 4):
            chord, root = CHORDS[bar % 4], ROOTS[bar % 4]
            for n in chord:
                pad.play(s.at(bar), n, s.at(1) - 20, 0.5)
            for k, st in enumerate(range(0, 16, 2)):
                chitarra.play(s.at(bar, st), (chord + [chord[0] + 12])[k % 4], 220, 0.6)
            for beat in range(4):
                kit.hit("kick", s.at(bar, beat * 4))
                basso.play(s.at(bar, beat * 4 + 2), root, 300, 0.7)
            for st in range(16):
                hat.hit("charleston", s.at(bar, st), 0.7 if st % 2 == 0 else 0.45)
    hat.pan_move(s.at(4), s.at(8), -1.0, 1.0)          # attraversa in "b"...
    hat.pan_move(s.at(8), s.at(12), 1.0, -1.0)         # ...e torna in "c"
    return s
