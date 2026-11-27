# /// script
# requires-python = ">=3.11"
# dependencies = ["mido>=1.3", "numpy>=1.26", "scipy>=1.11"]
# ///
"""Il giro completo per una canzone, uguale per tutte (lo lancia `make song NAME=<nome>`):

  1. songs/<nome>.py -> partitura (la funzione song())
  2. MIDI in midi/<nome>/ (multitraccia e una traccia per file, per qualunque DAW)
  3. voce: campioni delle parole + plugin voce_<nome> (solo se la canzone ha una voce)
  4. render con gli stessi plugin della DAW -> renders/<nome>/mix.wav (+ le singole tracce)
  5. sessione Ardour renders/<nome>/ardour/, export renders/<nome>/ardour.wav, confronto col render

Uso:  uv run tools/song.py <nome>                 tutto
      uv run tools/song.py <nome> --solo render   fino al render (per ascoltare in fretta)
"""
import argparse
import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from musica import ardour, compare, midi, render, voice  # noqa: E402
from musica.instruments import PALETTE  # noqa: E402
from ardour_audio import ardour_on  # noqa: E402  (tools/ardour_audio.py, accanto a questo script)

TOLERANCE_DB = 0.5     # oltre questo scarto tra DAW e render qualcosa non torna


def load_song(name):
    path = ROOT / "songs" / f"{name}.py"
    if not path.exists():
        raise SystemExit(f"non trovo {path.relative_to(ROOT)} (canzoni: "
                         f"{', '.join(p.stem for p in sorted((ROOT / 'songs').glob('*.py')) if p.stem != '__init__')})")
    spec = importlib.util.spec_from_file_location(f"songs.{name}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    song = mod.song().check()
    if song.name != name:
        raise SystemExit(f"songs/{name}.py crea la canzone '{song.name}': il nome deve coincidere col file")
    return song


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("nome")
    ap.add_argument("--solo", choices=["render"], help="fermati dopo il render")
    args = ap.parse_args()
    t0 = time.time()

    song = load_song(args.nome)
    out = ROOT / "renders" / song.name
    busy = ardour_on(out / "ardour") if args.solo != "render" else []
    if busy:
        raise SystemExit(f"Ardour e' aperto e puo' avere la sessione di {song.name} (pid "
                         f"{', '.join(map(str, busy))}): chiudilo prima di ricostruirla, altrimenti continua a "
                         f"suonare la versione vecchia e, salvando, la sovrascrive.\n"
                         f"Intanto il render si puo' ascoltare: make song-render NAME={song.name}")
    print(f"{song.name}: {song.bpm:g} BPM, {song.bars} battute, {song.length_seconds:.0f} s, "
          f"tracce {', '.join(f'{t.name} ({t.instrument}, {len(t.notes)} note)' for t in song.tracks)}")

    full, _ = midi.write(song, ROOT / "midi" / song.name)
    print(f"  MIDI: {full.relative_to(ROOT)} e una traccia per file")
    voice.build(song)
    info = render.render(song, out)
    compare.section_table(song, info["stems"], info["mix"])
    if args.solo == "render":
        print(f"fatto in {time.time() - t0:.0f} s. Ascolto: pw-play {info['mix'].relative_to(ROOT)}")
        return

    print("  Ardour: sessione ...")
    session = ardour.build(song, out, info["master"])
    exp = ardour.export(song, session, out / "ardour.wav")
    ardour.finish_session(song, session)    # dopo l'export: marcatori e vista iniziale per chi la apre
    ardour.mark_built(session)
    worst = compare.compare(exp, info["mix"], song, "Export di Ardour contro render")
    # strumenti non precisi al campione (FluidSynth: note a blocchi di 64 campioni) -> tolleranza piu' larga
    loose = {t.instrument: PALETTE[t.instrument]["tolerance_db"] for t in song.tracks
             if PALETTE[t.instrument].get("tolerance_db", 0) > TOLERANCE_DB}
    tolerance = max([TOLERANCE_DB, *loose.values()])
    if loose:
        print(f"tolleranza {tolerance:g} dB per {', '.join(loose)}: FluidSynth mette le note su blocchi di 64 "
              "campioni, in Ardour cadono un po' diversamente")
    verdict = "OK, la DAW suona come il render" if worst <= tolerance else "ATTENZIONE: la DAW si scosta dal render"
    print(f"\n{verdict}. Sessione: {(session / (song.name + '.ardour')).relative_to(ROOT)} "
          f"(make song-open NAME={song.name}). Fatto in {time.time() - t0:.0f} s.")
    if worst > tolerance:
        sys.exit(1)


if __name__ == "__main__":
    main()
