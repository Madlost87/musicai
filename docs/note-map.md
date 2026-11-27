# Mappa note MIDI e controlli

Fonte di verità: `KIT`, `VOICE` e i canali in `tools/export_midi.py`. Se cambi lì, aggiorna qui.

## Kit (traccia "Kit", canale 10)

Note compatte in 36–51, cioè i 16 pad di un Drum Rack di Ableton (C1–D#2).

| Nota | Nome (C3 = 60) | Suono |
| --- | --- | --- |
| 36 | C1 | kick |
| 37 | C#1 | tu |
| 38 | D1 | ki (anche la rullata del build) |
| 39 | D#1 | bam |
| 40 | E1 | clank |
| 41 | F1 | impact (crash all'ingresso di sezione) |
| 42 | F#1 | hat chiuso |
| 43 | G1 | shaker |
| 45 | A1 | riser (nota lunga 2 battute) |
| 46 | A#1 | hat aperto |
| 47 | B1 | drone (nota tenuta per la battuta) |
| 51 | D#2 | bam lungo (finale) |

## Voce (traccia "Voce", canale 2)

| Nota | Sillaba | Campione |
| --- | --- | --- |
| 48 | tu | `samples/voce_tu.wav` |
| 49 | ki | `samples/voce_ki.wav` |
| 50 | bam | `samples/voce_bam.wav` |

## Synth (traccia "Synth", canale 1)

Note reali del riff (Sol frigio, da Mi♭3 = 51 a Do4 = 60).

## Velocity

`velocity = guadagno nello sketch × 127`. Plugin o sampler devono usare **ampiezza = velocity / 127**
(curva lineare). Esempi: kick 127, bam 70 (55%), bam nei breakdown 56, shaker 32–76, drone 127 pieno / 64 basso,
note del synth 44–127 durante l'entrata graduale.

## Controlli (CC)

| CC | Traccia | Significato |
| --- | --- | --- |
| 91 | Kit, Voce | 0 = riverbero normale, 127 = modo breakdown (mandate grandi) |
| 74 | Synth | cutoff del filtro, scala log: 0 = 100 Hz, 127 = 8000 Hz |
| 7 | Synth | volume della traccia: 127 all'inizio (l'entrata graduale sta nella velocity, non qui) |

Gli stessi movimenti, sezione per sezione, sono in `midi/automazioni.csv` per chi preferisce ridisegnarli a mano.

## Canzoni del giro comune (`songs/`)

Stessa mappa del kit e stessi CC. La voce ha le parole della canzone: nota 48 = prima parola dichiarata in
`words=...`, 49 = seconda, e cosi' via (es. sottopasso: 48 su, 49 giù, 50 via). I MIDI sono in `midi/<canzone>/`:
uno multitraccia con le sezioni come marcatori e uno per traccia.

**Piano** (strumento `piano`: ACE Fluid Synth di Ardour con la raccolta FluidR3, es. `ferro_e_legno`): note
MIDI vere (60 = Do centrale), mai sul canale 10, che in FluidSynth è la batteria General MIDI. Qui la
velocity non è un volume lineare: FluidSynth la usa come un pianista, più forte e più brillante. Controlli:
CC64 = pedale di risonanza (127 giù, 0 su: `Track.pedal`), CC7 = volume della traccia.

**Suoni e batterie General MIDI** (strumenti `gm` e `gm_drums`, `musica/gm.py`):
- Suoni: canali 1-9 e 11-16, come gli altri strumenti; il canale 10 è delle batterie.
- Batterie: sempre sul canale 10. Colpi con la mappa General MIDI (note 35-81), per nome italiano: cassa 36,
  rullante 38, clap 39, charleston 42, charleston pedale 44, charleston aperto 46, crash 49, ride 51,
  campanaccio 56, tom… Valgono anche kick, snare, hat e ohat.
- Ogni cambio di suono è un blocco di tre messaggi, nell'ordine: banco (CC0, poi CC32) e cambio di programma.
  - Banco 0 per i suoni, 128 per le batterie (CC0 = 1, CC32 = 0).
  - Il blocco sta all'inizio, a ogni `switch` e di nuovo a ogni sezione: ACE Fluid Synth non ricorda il suono
    nel suo stato.
  - Il banco va scritto: senza, in Ardour le batterie non uscivano quelle scelte (diario, 27/11).
- Elenco di suoni, batterie e alias: `uv run tools/catalogo_gm.py --elenco`. Da ascoltare: `make catalogo-gm`.

**Synth con le manopole e basso acido** (`synth` con `preset=`, `acido`):
- Stessi controlli del synth (CC74 cutoff, CC7 volume), più CC71 risonanza (`Track.resonance`), CC73 attacco e
  CC72 rilascio. Il pitch bend sposta le note che suonano.
- Nell'acido una nota forte (forza > 0.8, velocity > 101) è un accento: filtro più aperto e un po' più volume.
- Scivolata dell'acido (`Track.slide`): la nota prima si allunga di 10 tick dentro quella nuova. Sul plugin a una
  voce la nota nuova "ruba" la voce senza spegnerla: niente ripartenza, l'altezza scivola. Il note off della nota
  prima arriva dopo e viene ignorato.

**Volume e pan nel tempo** (`Track.fader/fade/duck`, `Song.fade_in/fade_out`, `pan=`, `Track.pan/pan_move`):
non sono controlli MIDI, ma automazioni del fader e del pan in Ardour (tracce e master). Quindi non stanno nei
file `.mid` di `midi/<canzone>/`.

