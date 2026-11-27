"""musica — il giro comune a tutte le canzoni.

Una canzone (songs/<nome>.py) scrive solo la partitura: tracce, note, controlli, sezioni (musica.score).
Tutto il resto viene da qui, uguale per ogni canzone:
  musica.midi         partitura -> file MIDI (per Ardour, Ableton, ...)
  musica.voice        parole della canzone -> campioni (espeak-ng) -> plugin voce della canzone
  musica.render       partitura -> audio, suonato dagli STESSI plugin LV2 che usa la DAW (build/lv2render)
  musica.ardour       partitura -> sessione Ardour (tracce, regioni MIDI, plugin, master, marcatori) + export
  musica.compare      export della DAW contro render: sezione per sezione
Comando: `make song NAME=<nome>` (tools/song.py).
"""
from .score import KIT, Song, Track  # noqa: F401
