"""prova_volume — prova del giro per le automazioni di volume (27/11/2026). Non e' una canzone da ascoltare:
serve a verificare che render ed Ardour applichino gli stessi movimenti di volume (`make song NAME=prova_volume`
deve dire OK, e la tabella dei livelli deve mostrare i cali qui sotto).

12 battute a 120 BPM in Re minore, tre sezioni da 4:
  - pezzo intero: fade-in di 1 battuta, fade-out nelle ultime 2 (master);
  - Kit: volume che scende di 12 dB durante "b" e torna pieno a "c" (fader della traccia);
  - Piano: entra da -24 dB a 0 durante "a", scende a -12 dB durante "c";
  - Basso: si abbassa di 10 dB a ogni cassa e risale in 0,2 s (duck).
"""
from musica import Song

CHORDS = [[62, 65, 69], [62, 65, 70], [60, 65, 69], [60, 64, 67]]   # Rem, Sib, Fa, Do
ROOTS = [38, 34, 41, 36]


def song():
    s = Song("prova_volume", bpm=120)
    kit = s.track("Kit", "kit")
    bass = s.track("Basso", "synth")
    piano = s.track("Piano", "piano", plugin={"level": -4})

    bass.volume(0, 1.0)
    for name, bars in (("a", 4), ("b", 4), ("c", 4)):
        for bar in s.section(name, bars):
            for beat in range(4):
                kit.hit("kick", s.at(bar, beat * 4))
                kit.hit("hat", s.at(bar, beat * 4 + 2), 0.7)
            bass.cutoff(s.at(bar), 900)
            for st in range(0, 16, 2):                      # basso a crome: il duck si sente su ogni cassa
                bass.play(s.at(bar, st), ROOTS[bar % 4], 120 * 1.8, 0.8)
            for n in CHORDS[bar % 4]:
                piano.play(s.at(bar), n, s.at(1) - 40, 0.6)

    s.fade_in(1)
    s.fade_out(2)
    kit.fade(s.at(4), s.at(8) - 1, 0, -12)
    kit.fader(s.at(8), 0)
    piano.fade(0, s.at(4), -24, 0)
    piano.fade(s.at(8), s.at(12), 0, -12)
    bass.duck(kit, "kick", db=-10, release=0.2)
    return s
