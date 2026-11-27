# Il giro su Linux: dallo sketch ad Ardour

```
sketches/*.py  ──make render──▶  renders/*.wav  ──make play / make levels──▶  ascolto e misure
      │
      └──make midi──▶  midi/*.mid  ──import──▶  Ardour  ◀── plugin LV2 (make plugins / install-plugins)
```


## Il giro per una canzone qualsiasi (da usare per le canzoni nuove)

```
make song-render NAME=<nome>   # songs/<nome>.py -> renders/<nome>/mix.wav, suonato dai plugin (+ livelli)
make song-play NAME=<nome>     # ascolto
make song NAME=<nome>          # + MIDI, voce, sessione Ardour, export e confronto (deve dire OK)
make song-open NAME=<nome>     # apre renders/<nome>/ardour/<nome>.ardour
```

La sessione si apre con tempo, marcatori di sezione, tracce con le note, plugin con i parametri della canzone e
master tarato. Il sistema audio (PulseAudio) lo imposta `make song-open`; se Ardour lo chiede comunque:
PulseAudio, poi Start. Le sezioni sotto descrivono
il giro di industrial, nato prima: per le canzoni nuove non servono.

## 1. Comporre e modificare (con Claude, in chat)

Il pezzo vive in `sketches/industrial.py`: arrangiamento (`SECTIONS`), fraseggio (`PHRASE_A/B`),
riff (`RIFF`) e suoni (`snd_*`). Si chiede la modifica a parole, poi:

```
make render     # rigenera renders/industrial.wav
make levels     # livelli per sezione: controlla che i cali e i picchi siano dove devono
make play       # ascolto
```

## 2. Esportare per la DAW

```
make midi
```

Scrive in `midi/` il multitraccia `industrial.mid` (Kit, Voce, Synth, tempo 130), i file per singola parte
e `automazioni.csv`. Note, velocity e CC sono spiegati in [note-map.md](note-map.md).

## 3. Plugin (quando ci sono i .dsp)

```
sudo pacman -S faust      # una volta
make check                # deve dire 0 mancanti
make install-plugins      # compila faust/*.dsp e copia i .lv2 in ~/.lv2
```

Progetto dei plugin: [../faust/README.md](../faust/README.md).

## 4. In Ardour

**Il modo rapido:** `make ardour-test` costruisce la sessione completa e `make ardour-open` la apre.
Sessione `renders/ardour/industrial/`, 48 kHz, tempo 130, tre tracce con le note visibili nella timeline:

| Traccia | Catena |
| --- | --- |
| Kit | regione MIDI → `industrial_kit` (5 uscite) → `industrial_kit_fx` (riverbero, rumble) |
| Synth | regione MIDI → `industrial_synth` (4 uscite) → `industrial_fx` (riverbero, delay) |
| Voce | regione MIDI → `industrial_voice` (campioni dentro il plugin) → `industrial_fx` |
| Master | `industrial_master` (saturazione e tetto a −1 dBFS) |

Sistema audio: **PulseAudio**, lo imposta `make ardour-open` (se Ardour lo chiede: PulseAudio, poi **Start**).
Non ALSA: si scontra con PipeWire e il computer resta muto, anche le altre app.

**A mano, in una sessione nuova** (stessa cosa, passo per passo):

1. Nuova sessione: 48 kHz, tempo **130 BPM**, 4/4.
2. Sessione → Importa → `midi/industrial.mid`, "una traccia per canale/traccia", posizione "inizio sessione".
   Arrivano tre tracce MIDI: Kit, Voce, Synth.
3. Su ogni traccia lo strumento e **subito dopo** il suo effetto (tabella sopra). Strumento ed effetto hanno
   più canali di una traccia stereo (kit 5, synth e voce 4): nel "pin manager" del plugin le uscite dello
   strumento vanno negli ingressi dell'effetto nello stesso ordine, e la traccia deve uscire con **2** canali
   (con 4–5 uscite il panner le spalma sul master e il volume sale di 3 dB).
4. I CC (91 riverbero, 74 cutoff, 7 volume) sono nel MIDI e i plugin li ascoltano già: niente da collegare.
5. Master: `industrial_master` sul bus master.
6. Riferimento: importa `renders/industrial.wav` su una traccia audio muta, per confronti A/B.
7. Esporta il mix e misuralo: `uv run tools/levels.py percorso/export.wav`.

## Stato

| Pezzo | Stato |
| --- | --- |
| Sketch, render, ascolto, misure | pronto |
| Export MIDI (note, velocity, CC, csv) | pronto |
| Campioni voce | pronti in `samples/` |
| Plugin kit, synth, voce, fx, master | compilati, installati, verificati A/B (`make ab`) e in Ardour (`make ardour-test`) |
| Faust installato | sì (2.88) |
