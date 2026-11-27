# /// script
# requires-python = ">=3.11"
# dependencies = ["mido>=1.3", "numpy>=1.26", "scipy>=1.11"]
# ///
"""Catalogo dei suoni General MIDI di FluidR3, da ascoltare per scegliere a orecchio (`make catalogo-gm`).

renders/catalogo_gm/mix.wav: ogni suono per 3 secondi (2 battute a 160 BPM: arpeggio e accordo), famiglia per
famiglia, poi le 31 batterie con un ritmo semplice. renders/catalogo_gm/elenco.txt: minuto:secondo, numero, nome
in FluidR3, alias italiani, livello. Stessi plugin e stesso render delle canzoni (musica.render).

Uso:  uv run tools/catalogo_gm.py            catalogo da ascoltare (~8 minuti di audio, ~1 minuto di render)
      uv run tools/catalogo_gm.py --elenco   solo l'elenco dei nomi, subito (per scrivere le canzoni)
"""
import argparse
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from musica import Song, gm, render  # noqa: E402

BPM = 160                                   # 2 battute = 3 secondi
FAMILIES = ["Pianoforti", "Percussioni intonate", "Organi", "Chitarre", "Bassi", "Archi", "Insiemi e cori",
            "Ottoni", "Ance", "Flauti", "Synth solisti", "Synth tappeto", "Synth effetti", "Etnici", "Percussioni",
            "Effetti sonori"]
LOW = set(range(32, 40)) | {43, 58}         # bassi, contrabbasso, tuba: piu' in basso
MID_LOW = {42, 57, 70}                      # violoncello, trombone, fagotto
HIGH = {8, 9, 10, 72, 78, 112}              # celesta, glockenspiel, carillon, ottavino, fischio, campanellini


def base_note(p):
    return 36 if p in LOW else 48 if p in MID_LOW else 72 if p in HIGH else 60


def build():
    """La partitura del catalogo e i suoi spazi: [(battuta, "suono"/"batteria", numero)]."""
    s = Song("catalogo_gm", bpm=BPM)
    sounds = s.track("Suoni", "gm", sound=0)
    drums = s.track("Batterie", "gm_drums", kit=0)
    slots = []
    for f, family in enumerate(FAMILIES):
        sec = s.section(family.lower(), 16)
        for k in range(8):
            p, bar = f * 8 + k, sec[0] + 2 * k
            sounds.switch(s.at(bar), p)
            b = base_note(p)
            if p >= 120:                    # effetti sonori: una nota lunga
                sounds.play(s.at(bar), b, s.at(1, 12), 0.8)
            else:
                for i, d in enumerate((0, 4, 7, 12)):
                    sounds.play(s.at(bar, 4 * i), b + d, 4 * 120 * 0.9, 0.75)
                for d in (0, 4, 7):
                    sounds.play(s.at(bar + 1), b + d, 12 * 120, 0.75)
            slots.append((bar, "suono", p))
    kits = sorted(gm.kits())
    sec = s.section("batterie", 2 * len(kits))
    for k, kit in enumerate(kits):
        bar = sec[0] + 2 * k
        drums.switch(s.at(bar), kit)
        drums.hit("crash", s.at(bar), 0.7)
        for b2 in (bar, bar + 1):
            for st in (0, 8):
                drums.hit("cassa", s.at(b2, st), 0.9)
            for st in (4, 12):
                drums.hit("rullante", s.at(b2, st), 0.8)
            for st in range(0, 16, 2):
                drums.hit("charleston aperto" if (b2, st) == (bar + 1, 14) else "charleston", s.at(b2, st), 0.6)
        for st, hit in zip((12, 13, 14, 15), ("tom alto", "tom medio", "tom basso", "tom basso 2")):
            drums.hit(hit, s.at(bar + 1, st), 0.7)
        slots.append((bar, "batteria", kit))
    return s.check(), slots


def elenco():
    snd, kits = gm.sounds(), gm.kits()
    for f, family in enumerate(FAMILIES):
        print(f"\n{family}")
        for p in range(f * 8, f * 8 + 8):
            al = ", ".join(gm.aliases_of(p))
            print(f"  {p:3d}  {snd[p]:<24} {al}")
    print("\nBatterie (gm_drums, kit=...)")
    for p, name in kits.items():
        print(f"  {p:3d}  {name:<24} {', '.join(gm.aliases_of(p, kit_=True))}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elenco", action="store_true", help="solo l'elenco dei nomi, senza render")
    if ap.parse_args().elenco:
        return elenco()
    s, slots = build()
    out = ROOT / "renders" / "catalogo_gm"
    info = render.render(s, out)
    snd, kits = gm.sounds(), gm.kits()
    lines = [f"Catalogo General MIDI di FluidR3: {out / 'mix.wav'}, 3 secondi per suono.",
             "Livello: RMS del suono nel suo spazio (per confrontare i volumi; 0 dB = fondo scala).", "",
             f"{'tempo':>6}  {'n.':>3}  {'nome in FluidR3':<24} {'livello':>8}  alias italiani"]
    for bar, kind, p in slots:
        t = s.seconds(s.at(bar))
        a, b = int(t * render.SR), int((t + s.seconds(s.at(2))) * render.SR)
        x = info["stems"]["Suoni" if kind == "suono" else "Batterie"][a:b]
        level = 10 * np.log10(np.mean(x ** 2) + 1e-20)
        if kind == "batteria" and p == min(kits):
            lines += ["", "Batterie (gm_drums, kit=...)"]
        name = snd[p] if kind == "suono" else kits[p]
        lines.append(f"{int(t // 60):3d}:{int(t % 60):02d}  {p:3d}  {name:<24} {level:6.1f} dB  "
                     + ", ".join(gm.aliases_of(p, kit_=kind == "batteria")))
    (out / "elenco.txt").write_text("\n".join(lines) + "\n")
    print(f"  elenco: {out / 'elenco.txt'}   ascolto: pw-play {out / 'mix.wav'}")


if __name__ == "__main__":
    main()
