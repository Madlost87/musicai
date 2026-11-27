# musicaai

Musica fatta con Claude: le canzoni si scrivono come codice Python, si ascoltano subito e passano in una DAW
(Ardour; Ableton più avanti) come MIDI + plugin, effetti compresi: i nostri plugin Faust e gli strumenti che
vengono con Ardour (ACE Fluid Synth). Claude serve per scrivere la musica; il passaggio in DAW è uno script
uguale per ogni canzone.

Canzoni:
- **industrial** — techno industrial, 130 BPM, ~4 minuti, sul fraseggio "tu-ki tu-ki bam bam" (sketch numpy,
  nato prima del giro comune: `sketches/industrial.py`);
- **sottopasso** — techno scura, 122 BPM, ~1:40, voce "su, giù, via": la prima scritta col giro comune
  (`songs/sottopasso.py`);
- **ferro_e_legno** — techno malinconica, 120 BPM, ~2 minuti: il pianoforte di Ardour (ACE Fluid Synth con
  FluidR3) insieme a kit, basso e voce "ferro, legno", con la batteria che entra crescendo, la cassa che
  schiaccia il basso e il fade-out finale (`songs/ferro_e_legno.py`);
- **prova_volume**, **prova_gm**, **prova_pan** — non sono canzoni: 12 battute ciascuna che provano nel giro
  completo le automazioni di volume, gli strumenti General MIDI e il pan;
- **prova_synth** — prova e vetrina del synth con le manopole: una sezione per suono (pad, pluck, lead, acido,
  basso), poi tutti insieme;
- **prova_effetti** — prova e vetrina degli effetti: tutti gli effetti del catalogo, due catene, tre manopole che
  cambiano nel tempo.

## Il giro, in breve

1. Si chiede a parole una canzone o una modifica: Claude scrive `songs/<nome>.py` (la parte di fantasia).
2. `make song-render NAME=<nome>` e `make song-play NAME=<nome>`: si ascolta, si chiede la modifica, si riascolta.
   Il render usa gli stessi plugin di Ardour, quindi quello che si sente è quello che suonerà la sessione.
3. Quando il pezzo va bene: `make song NAME=<nome>` (sessione Ardour, export e confronto col render: deve dire
   OK), poi `make song-open NAME=<nome>`.

Dal punto 2 in poi sono solo comandi: Claude non serve. La prova: `make da-zero NAME=<nome>` copia i soli sorgenti
in una cartella nuova, con una "casa" vuota (niente plugin installati, niente impostazioni di Ardour), e lancia
`make song`: deve finire con OK (27/11: ferro_e_legno, plugin compilati da zero, OK in 4 minuti).

## Cosa può contenere una canzone

| Cosa | Nella partitura (`musica/score.py`) | In Ardour |
| --- | --- | --- |
| strumenti | `kit` (batteria industrial), `synth` (basso), `voice` (parole, voce espeak), `piano` (ACE Fluid Synth) | plugin sulla traccia |
| i 128 suoni General MIDI di FluidR3 | `s.track("Archi", "gm", sound="archi")`: nome, alias italiano o numero; `switch` per cambiarlo a metà | ACE Fluid Synth, cambio di suono nella regione |
| le 31 batterie General MIDI (TR-808, Standard, Jazz, Brush...) | `s.track("808", "gm_drums", kit="TR-808")`, colpi per nome: `hit("cassa")`, `hit("rullante")` | ACE Fluid Synth sul canale 10 |
| synth con carattere: pad, lead, pluck (e il basso di partenza) | `s.track("Pad", "synth", preset="pad")`; manopole a piacere con `plugin={"risonanza": 0.4, ...}`; `resonance()` nel tempo | `industrial_synth2` con le manopole impostate |
| basso acido alla 303 | `s.track("Acido", "acido")`; `slide()` per la nota che scivola dalla precedente, nota forte = accento | `industrial_acid` (una voce sola) |
| note e dinamica | `hit`, `play`, `say`, con la forza di ogni nota | regione MIDI |
| movimenti degli strumenti | filtro del basso (`cutoff`), volume di synth e piano (`volume`), riverbero da breakdown di kit e voce (`reverb`), pedale del piano (`pedal`) | controlli MIDI nella regione |
| volume di una traccia nel tempo | `fader`, `fade` | automazione del fader |
| posizione tra sinistra e destra, fissa o in movimento | `pan=` nella traccia (-1 sinistra … +1 destra), `pan`, `pan_move` | pan della traccia (bilanciamento) e sua automazione |
| una traccia che si abbassa a ogni colpo di un'altra (la cassa che schiaccia il basso) | `duck` | automazione del fader |
| fade del pezzo intero | `fade_in`, `fade_out` | automazione del fader del master |
| effetti in catena su una traccia: riverberi (`sala`, `stanza`, `plate`, `riflessioni`, `riverbero`), `eco`, `eq`, `compressore` | `effects=[("sala", {"riverbero": 30}), ("eq", {"bassi": -3})]` nella traccia; manopole per alias italiano o nome del plugin | riverberi Dragonfly ed effetti ACE di Ardour, nello stesso ordine, prima del fader |
| effetti che cambiano nel tempo | `effect_move("sala", "riverbero", da, a, 25, 70)`, `effect` | automazione della manopola del plugin |
| effetti e master | impostazioni scelte per la canzone | gli stessi plugin con le stesse impostazioni |

Per scegliere i suoni a orecchio: `make catalogo-gm` (tutti i suoni e le batterie, 3 secondi l'uno, con l'elenco
dei tempi in `renders/catalogo_gm/elenco.txt`); solo i nomi: `uv run tools/catalogo_gm.py --elenco`.

Il pan di Ardour sulle nostre tracce è un **bilanciamento**: verso sinistra si abbassa il canale destro (a -1 resta
solo il sinistro), verso destra il contrario. Per i suoni quasi mono è come spostarli.

Non ancora: il resto del [piano dei pacchetti](docs/pacchetti/README.md) (strumenti campionati di qualità, mix e
master, altri strumenti nostri, aiuti di scrittura).

## Comandi

```
make song NAME=sottopasso         # tutto: MIDI, voce, render coi plugin, sessione Ardour, export, confronto
make song-render NAME=sottopasso  # solo fino al render, per ascoltare in fretta (con tabella dei livelli)
make song-play NAME=sottopasso    # ascolta renders/sottopasso/mix.wav
make song-open NAME=sottopasso    # apre la sessione in Ardour
make da-zero NAME=sottopasso      # prova che il giro è solo script: sorgenti puliti e casa vuota, deve dire OK
make catalogo-gm                  # i suoni e le batterie General MIDI da ascoltare, con l'elenco dei tempi

make check            # cosa è installato e cosa manca
make install-plugins  # compila i plugin cambiati e li copia in ~/.lv2
make ab               # confronta i plugin con lo sketch di industrial, suono per suono
```

Industrial: `make render`, `make play`, `make levels`, `make midi`, `make ardour-test`, `make ardour-open`.
Altri sketch: `make render SKETCH=techno`, `make play SKETCH=giro`.

## Struttura

| Cartella | Cosa c'è |
| --- | --- |
| `songs/` | le canzoni del giro comune: `song()` costruisce la partitura (esempio: `sottopasso.py`) |
| `musica/` | il giro comune: partitura, MIDI, voce, automazioni di volume, render coi plugin, sessione Ardour, confronto |
| `sketches/` | gli sketch numpy: `industrial.py`, `industrial_v1.py` (2 min, senza synth), `techno.py`, `giro.py` |
| `samples/` | campioni delle voci (espeak-ng, rigenerabili): industrial in `samples/`, le altre in `samples/<nome>/` |
| `renders/` | audio e sessioni generate (non versionato): `renders/<nome>/mix.wav`, `ardour.wav`, `ardour/` |
| `midi/` | export per le DAW: industrial in `midi/`, le altre canzoni in `midi/<nome>/` |
| `faust/` | plugin LV2: kit, kit_fx, synth, voce, fx, master (stato in `faust/README.md`) |
| `tools/` | `song.py` (il giro), mini-host LV2 (`lv2render.c`), correzione di Faust (`patch_faust_lv2.py`), strumenti di industrial (export MIDI, livelli, confronti A/B, prova in Ardour) |
| `docs/` | [pacchetti: il piano verso il pacchetto completo](docs/pacchetti/README.md), [giro su Linux](docs/workflow-linux.md), [mappa note](docs/note-map.md), [appunti Ableton](docs/ableton.md), [diario](docs/diario.md) |

## Requisiti (Arch Linux)

`uv`, `pipewire` (pw-play), `espeak-ng`, `fluidsynth` + `soundfont-fluid` per gli sketch;
`faust`, `lv2`, `lilv`, `base-devel` per i plugin e il mini-host; `ardour` come DAW, `soundfont-fluid` per il
pianoforte di Ardour. `make check` dice cosa manca.
