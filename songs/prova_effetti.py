"""prova_effetti — prova del giro per gli effetti di qualita' (27/11/2026): tutti gli effetti del catalogo, due catene
e tre manopole che cambiano nel tempo (`make song NAME=prova_effetti` deve dire OK). Serve anche da vetrina.

12 battute a 120 BPM in Re minore, tre sezioni da 4:
  - Piano con la sala, il cui riverbero cresce in "b";
  - Pluck con l'eco a 3 sedicesimi, che cresce in "c";
  - Kit con equalizzatore (bassi su, acuti giu') e compressore;
  - Pad con plate e prime riflessioni, il plate che cresce in "c";
  - Archi (General MIDI) con stanza e riverbero ACE.
"""
from musica import Song

CHORDS = [[62, 65, 69], [62, 65, 70], [60, 65, 69], [60, 64, 67]]   # Rem, Sib, Fa, Do
ROOTS = [38, 34, 41, 36]


def song():
    s = Song("prova_effetti", bpm=120)
    piano = s.track("Piano", "piano", effects=[("sala", {"riverbero": 25, "durata": 2.5})])
    pluck = s.track("Pluck", "synth", preset="pluck",
                    effects=[("eco", {"sedicesimi": 3, "mix": 30, "ripetizioni": 40})])
    kit = s.track("Kit", "kit", effects=[("eq", {"bassi": 4, "acuti": -3}),
                                         ("compressore", {"soglia": -20, "rapporto": 4, "guadagno": 4})])
    pad = s.track("Pad", "synth", preset="pad",
                  effects=[("plate", {"riverbero": 20}), ("riflessioni", {"riverbero": 15})])
    archi = s.track("Archi", "gm", sound="archi", effects=[("stanza", {"riverbero": 30}), ("riverbero", {"mix": 0.2})])

    for name in ("a", "b", "c"):
        for bar in s.section(name, 4):
            chord, root = CHORDS[bar % 4], ROOTS[bar % 4]
            for n in chord:
                piano.play(s.at(bar), n, s.at(0, 6), 0.6)
                pad.play(s.at(bar), n - 12, s.at(1) - 30, 0.5)
            piano.play(s.at(bar, 8), chord[2] + 12, s.at(0, 4), 0.5)
            for k, st in enumerate((0, 6, 10)):                 # pluck sparso, per sentire l'eco
                pluck.play(s.at(bar, st), chord[k] + 12, 150, 0.7)
            for beat in range(4):
                kit.hit("kick", s.at(bar, 4 * beat))
            for st in (2, 6, 10, 14):
                kit.hit("hat", s.at(bar, st), 0.8)
            kit.hit("clank", s.at(bar, 4), 0.7)
            kit.hit("clank", s.at(bar, 12), 0.7)
            archi.play(s.at(bar), root + 24, s.at(1) - 30, 0.55)
    piano.effect_move("sala", "riverbero", s.at(4), s.at(8), 25, 70)
    pad.effect_move("plate", "riverbero", s.at(8), s.at(12), 20, 60)
    pluck.effect_move("eco", "mix", s.at(8), s.at(12), 30, 70)
    return s
