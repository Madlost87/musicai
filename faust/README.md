# Plugin Faust — progetto

Obiettivo: portare in una DAW i suoni di `sketches/industrial.py` **vivi**, effetti compresi,
come plugin che suonano dal MIDI esportato da `make midi`.

Stato (27/11/2026): **tutti i plugin fatti**, verificati uno per uno (`make ab`) e nel pezzo intero in Ardour
(`make ardour-test`: entro ±0.7 dB dallo sketch per sezione e per banda).

| File | Cosa | Stato |
| --- | --- | --- |
| `industrial.lib` | i suoni dello sketch (`kitvoice`, `synthvoice`, `voxvoice`) e gli effetti (`kitfx`, `busfx`, `master`) | verificato A/B |
| `industrial_kit.dsp` | strumento: i colpi, 64 voci (32 attive), 5 uscite | fatto |
| `industrial_kit_fx.dsp` | effetto: riverbero + rumble con ducking + volume d'uscita | fatto, tarato |
| `industrial_synth.dsp` | strumento: basso sabbioso, 16 voci (8 attive), CC74 cutoff, CC7 volume, 4 uscite | fatto, invariato (le canzoni già fatte) |
| `industrial_synth2.dsp` | strumento: il synth con le manopole (`synthvoice2`), 32 voci (16 attive), preset basso/pad/lead/pluck da `musica/instruments.py`, CC71 risonanza, CC73 attacco, CC72 rilascio, pitch bend | fatto (pacchetto 1.3) |
| `industrial_acid.dsp` | strumento: basso acido alla 303, stessa voce, una voce sola: note legate = scivolata, note forti = accento | fatto (pacchetto 1.3) |
| `industrial_voice.dsp` | strumento: voce tu/ki/bam con i campioni **dentro** il plugin, CC91, 4 uscite | fatto |
| `voce_<canzone>` | come sopra con le parole di una canzone di `songs/` (generato in `build/voices/`) | automatico |
| `industrial_fx.dsp` | effetto per synth e voce: riverbero + delay a ottavo puntato | fatto, tarato |
| `industrial_master.dsp` | effetto per il master: passa-alto 25 Hz, saturazione tanh, tetto −1 dBFS | fatto, tarato |
| `industrial_voice_samples.lib` | i campioni della voce come tabella (generato da `tools/make_voice_lib.py`) | generato |
| `test_*.dsp` | test per `make ab` (non sono plugin) | in uso |

Comandi: `make plugins`, `make install-plugins` (in `~/.lv2`), `make ab` (confronto con lo sketch),
`make ardour-test` (pezzo intero in Ardour), `make ardour-open` (apre la sessione).

## Due errori dell'architettura LV2 di Faust (corretti in `tools/patch_faust_lv2.py`)

`make plugins` compila con una copia corretta di `/usr/share/faust/lv2.cpp` (in `build/faust-arch/`):

1. **Memoria**: negli strumenti il buffer d'ingresso fittizio viene allocato per gli ingressi (0) e riempito
   per le uscite (4–5). Scrive fuori dalla memoria: Ardour crollava a caso ("double free", "corrupted size"),
   in chiusura (anche l'interfaccia) o aggiungendo processori.
2. **Tempo**: tutte le note di un blocco audio partivano all'inizio del blocco (fino a ~21 ms di ritardo con
   blocchi da 1024 a 48 kHz). Ora ogni nota parte al campione esatto (verificato con `build/lv2render`).

Altre cose da sapere su `faust2lv2`:
- il plugin parte con **metà** delle voci dichiarate (`nvoices`): per questo kit 64 → 32, synth e voce 16 → 8;
- al primo blocco audio applica il numero di voci e spegne le note arrivate in quel blocco (in una DAW non
  conta: il plugin gira a vuoto prima del Play);
- la primitiva `soundfile` non funziona (la funzione che carica i file e' vuota): i campioni della voce sono
  incorporati come tabella (`waveform`).

## Risultati del confronto A/B (`make ab`, 27/11/2026)

- Colpi singoli: livello efficace entro ~0.7 dB dallo sketch per tutti i suoni, stessi tempi di decadimento
  e stessa brillantezza (centroide entro ~5%). Eccezioni innocue: picco dell'impact ~3 dB più basso
  (rumore gaussiano contro uniforme, valore efficace identico); drone ±2 dB a seconda di dove cade il
  battimento lento tra le seghe scordate.
- Correzioni fatte grazie al confronto: rumore di Faust scalato ×√3 (era 4.8 dB sotto lo sketch),
  normalizzazione del drone 3.9 (misurata) invece di 3.
- Fx: stesso ingresso (16 battute di cassa e fraseggio) nelle due catene → **reverb return 1.75**,
  **rumble drive 1.18**. Ritaratura automatica a ogni `make ab`.
- Volume d'uscita dell'fx: **−16 dB** di default. Senza, il kit in Ardour arrivava oltre 0 dBFS
  (12.7% di campioni saturi: lo sketch normalizza alla fine, una DAW no). Con −16 dB le tracce arrivano al
  master esattamente come lo sketch prima del suo master, abbassato di 16 dB; `industrial_master` riporta il livello.
  (Il −19.8 dBFS misurato il 27/11 mattina col solo kit era 3 dB troppo alto per le uscite della traccia, vedi sotto.)
- CPU: una voce del kit costa ~1% di un core, quindi ~33% con 32 voci attive. Se serve, abbassare il controllo
  "polyphony" del plugin.

## Perché il kit è diviso in due plugin

L'architettura LV2 di Faust (`/usr/share/faust/lv2.cpp`, versione 2.88) ha due modalità: **strumento**
polifonico (parametri `freq`, `gain`, `gate` impostati dall'host a ogni nota, `gain = velocity / 127`)
oppure **effetto**. Non ha una sezione di effetti globale dopo le voci, e dal MIDI accetta solo CC (`[midi:ctrl N]`).
Riverbero e rumble devono lavorare sulla somma di tutti i colpi, quindi stanno in un secondo plugin:

```
MIDI ──▶ industrial_kit (32 voci attive) ──5 canali──▶ industrial_kit_fx ──▶ stereo
         L, R, mandata, cassa, impulsi cassa      riverbero + rumble
```

Ogni voce calcola tutti i suoni e tiene solo quello della sua nota (Faust calcola sempre tutti i rami):
costa CPU, da misurare. Le voci libere sono riusate in coda (la più vecchia per prima): con 32 voci
una coda lunga viene tagliata solo dopo ~1.3 s di note fitte.

## Regole comuni

- Formato su Linux: **LV2** (`faust2lv2`), per Ardour. Per Ableton vedi `docs/ableton.md`.
- Parametri di default = valori dello sketch, così il plugin "appena caricato" suona come il render.
- Velocity → ampiezza lineare: `gain = velocity / 127` (lo stesso patto dell'exporter MIDI).
- Il tempo non arriva sempre dall'host: ogni plugin che ne ha bisogno ha una manopola **BPM** (default 130).
- Riverbero: `re.zita_rev1_stereo`, tarato su coda ~1.8 s e taglio acuti ~6 kHz come la stanza dello sketch.
  Se il carattere non basta: caricare la stessa risposta all'impulso dello sketch (costa più CPU).

## industrial_kit — colpi, riverbero, rumble

Un solo plugin stereo, uscita già mixata. Note: vedi `docs/note-map.md`.

| Voce | Nota | Sintesi (dallo sketch) | Mandata riverbero (normale → breakdown) |
| --- | --- | --- | --- |
| kick | 36 | sinusoide 155→45 Hz in ~30 ms, decay 0.17 s, click di rumore, tanh ×3.5 | 0 → 0 |
| tu | 37 | sinusoide 200 Hz con pitch che scende, decay 0.07 s + lamiera 196 Hz, tanh ×2.8 | 0.05 → 0.3 |
| ki | 38 | lamiera 2350 Hz (parziali 1, 1.34, 1.79, 2.41, 2.93) + rumore >5 kHz, decay 12–30 ms | 0.05 → 0.3 |
| bam | 39 | sinusoide 158→38 Hz decay 0.09 s + lamiera 87 Hz decay 0.08 s + rumore 150–1200 Hz, tanh ×1.8, passa-basso 2.2 kHz, **gate 1.5 sedicesimi** | 0.05 → 0.3 |
| clank | 40 | lamiera 523 Hz, decay 50 ms | 0.2 |
| impact | 41 | rumore >3 kHz, decay 0.5 s | 0.4 |
| hat | 42 | rumore >7.5 kHz + lamiera 3100 Hz, decay 18 ms | 0 |
| shaker | 43 | rumore 4.5–11 kHz, attacco 6 ms, decay 30 ms, grani diversi a ogni colpo | 0 |
| riser | 45 | 2 battute: sweep 150→3000 Hz + rumore >1.5 kHz, rampa quadratica (durata dalla manopola BPM) | 0.3 |
| hat aperto | 46 | come hat, decay 90 ms | 0.1 |
| drone | 47 | 5 seghe scordate (49, 49.4, 73.4, 103.8, 104.3 Hz), passa-basso 450 Hz, suona finché la nota è tenuta | 0.2 |
| bam lungo | 51 | il bam senza gate (coda ~1 s), per il finale | 0.6 |

Parametri del kit: `bpm` (130, serve per il gate del bam e la durata del riser), **reverb mode** (CC91:
0 = mandate normali, 1 = breakdown, colonna di destra), `level`. I volumi di mix dello sketch (bam al 55%,
hat 0.9/0.5, …) **non** sono nel plugin: viaggiano nella velocity del MIDI esportato.

Parametri di `industrial_kit_fx`: ritorno riverbero (1.75, tarato) e lunghezza (2.5 s); **rumble**: livello (0.4),
lunghezza coda (3.5 s), taglio (140 Hz), drive (1.18, tarato), profondità ducking (0.95), rilascio ducking (0.12 s),
uscita (−16 dB). Il rumble esce in controfase rispetto alla cassa, come nello sketch.
Catena del rumble: cassa → riverbero lungo e scuro → passa-basso → saturazione → ducking a ogni impulso cassa.

Differenze note rispetto allo sketch:
- clank sempre al centro (nello sketch alterna sinistra/destra);
- la rullata di ki del build usa la mandata normale del ki (0.05; nello sketch 0.2);
- il drone è normalizzato con un valore fisso invece che sul massimo reale;
- riverbero e rumble algoritmici invece della stanza generata da rumore.

## industrial_synth — basso sabbioso (+ industrial_fx per delay e riverbero)

Polifonico, suona `midi/industrial_synth.mid` (Mi♭3–Do4). Numeri di `snd_synth()`:

- Oscillatori: 2 seghe scordate (±0.4%) + quadra un'ottava sotto, livelli 0.4 / 0.4 / 0.3, fase azzerata a ogni nota.
- Filtro: passa-basso a `cutoff` con "pizzico": per ~50 ms prevale la versione a `cutoff × 2`.
- Sabbia: un valore ogni 4 campioni (a 44.1 kHz, uguale anche a 48) quantizzato a 24 livelli (mix 40%) + fruscio a 3 kHz (2.5%).
- Inviluppo: attacco 3 ms, calo al 65% in ~80 ms; dopo il rilascio resta pieno 30 ms e sfuma in altri 30. Saturazione tanh ×2.2.
- Pulizia: passa-basso 2.5 kHz, passa-alto 90 Hz (niente sub).
- MIDI: **CC74 → cutoff** (0 = 100 Hz, 127 = 8 kHz, logaritmico), **CC7 → volume della traccia**, velocity → volume della nota.
- Uscite: stereo asciutto, mandata riverbero 0.08, mandata delay 0.25 → `industrial_fx`.

`industrial_fx` (anche per la voce): riverbero zita (ritorno **1.98**, tarato sul synth) + delay a ottavo puntato
(3 sedicesimi a BPM), 4 ripetizioni ×0.4, alternate sinistra/destra 80/20, scurite a 1.8 kHz. Uscita −16 dB come il kit.

A/B (`make ab`): livelli, picchi e durate identici allo sketch per tutte le note, brillantezza fino al 7% più bassa;
delay identico al centesimo di dB.

## industrial_voice — voce campionata (e voce_<canzone>)

Note 48 = tu, 49 = ki, 50 = bam. Il campione suona fino in fondo anche se la nota è più corta.
`voxvoice` riceve i campioni come argomenti: le canzoni del giro comune hanno un plugin `voce_<canzone>` con le
loro parole (nota 48 = prima parola, 49 = seconda, ...), generato e compilato da `musica/voice.py`.
Trattamento di `snd_voice()`: megafono 250–3500 Hz, tanh ×3, bitcrush (un valore ogni 3 campioni, 16 livelli, mix 30%),
sfumatura degli ultimi 20 ms, volume finale calcolato da `tools/make_voice_lib.py`. CC91 come il kit: mandata
al riverbero 0.12 normale, 0.35 nei breakdown. A/B: forma d'onda uguale allo sketch al 99%.

## industrial_master — colore finale

Passa-alto 25 Hz → guadagno d'ingresso **12.9 dB** → `tanh(1.2 x)` → uscita **−0.6 dB** → tetto a −1 dBFS.
Nello sketch il guadagno viene dal pezzo intero (divide per il 99.9 percentile); qui è un numero tarato con
`make ab` (ultima riga) per tracce che escono a −16 dB come quelle dei plugin. Se cambi i volumi d'uscita
degli fx, ritara anche questo.

## Prova in Ardour (`make ardour-test`, 27/11/2026)

Ardour 9.8 senza interfaccia: `tools/ardour_test.py` crea `renders/ardour/industrial/` (48 kHz, tempo 130,
tracce Kit, Synth, Voce + master), la esporta in `renders/ardour_industrial.wav` e la confronta con lo sketch intero.

- **Note vere nella timeline**: senza interfaccia Ardour non importa `.mid`; il test fa suonare le note a
  processori Lua temporanei, ne fa il bounce in una regione MIDI e poi li toglie. La sessione finale non ha script.
- **Uscite della traccia a 2**: con strict I/O spento la traccia prendeva 4–5 uscite (quante lo strumento) e il
  panner le spalmava sul master: +3 dB su ogni traccia. Il test le riporta a 2.
- **Rumble in controfase**: con il riverbero zita il rumble si sommava in fase con la cassa (+2 dB sotto i 60 Hz);
  nello sketch è in controfase. Polarità invertita in `kitfx`: ora coincide.
- Risultato: volume medio uguale allo sketch (+0.1 dB), ogni sezione e banda entro ±0.7 dB (l'ultima battuta,
  coda del bam finale, −0.7). Picco −1.0 dBFS, nessun campione al tetto.
- `ardour9-export` ora chiude senza crash (era l'errore di memoria di Faust).
- **Vista iniziale** per `make ardour-open`: il test scrive nella sessione "tracce visibili: tutte" (altezze
  adattate alla finestra), zoom sul pezzo intero e gamma di note di ogni traccia sul suo contenuto
  (`uv run tools/ardour_test.py --vista` la riscrive senza rifare la sessione).

## Come verificare

- `make plugins` deve finire senza errori e lasciare i `.lv2` in `build/lv2/`.
- `make ab`: compila i test con `faust2sndfile`, suona ogni colpo dal plugin e dallo sketch e li confronta
  (picco, RMS, tempo a −20 dB, centroide); poi ritara l'fx. Ascolto: `renders/ab_kit_plugin.wav` e
  `renders/ab_kit_sketch.wav`. Nota: `faust2sndfile` scrive a 16 bit, quindi i test tengono i segnali sotto 1.
- `build/lv2render` (`make build/lv2render`): suona un plugin installato da un file di eventi MIDI, senza DAW.
  È servito a trovare i 3 dB di Ardour e il rumble in fase: i plugin da soli erano già identici allo sketch.
  Oggi fa il render di tutte le canzoni, anche con plugin non nostri (ACE Fluid Synth di Ardour): esegue
  subito il lavoro che il plugin affida al suo "aiutante" (worker, es. caricare i campioni), dichiara la
  dimensione massima dei blocchi, mette a 1 la porta "freewheeling" (render fuori tempo reale come l'export di
  Ardour), carica un preset LV2 (`--preset`, come Ardour) e collega anche le uscite di messaggi. `--ports URI`
  elenca le porte lette da lilv: le usa `musica/instruments.py` per trovare i parametri per nome.
- Strumenti di Ardour (ACE Fluid Synth): il file da caricare (il `.sf2`) sta nello stato del plugin. Il giro
  scrive un preset in `~/.lv2/musicaai_preset.lv2` (`rdfs:label "musicaai piano"`), che il render e la sessione
  caricano nello stesso modo. Ardour carica il file in sottofondo, quindi la costruzione aspetta 3 s prima di
  salvare e poi controlla che la sessione l'abbia salvato (`plugins/<id>/stateN/state.ttl` più un link in
  `externals/`). FluidSynth applica le note a blocchi di 64 campioni contati da quando parte: il render e
  l'export possono differire fino a ~1 dB in una banda dove le note gravi si sovrappongono. Verificato
  spostando di 37 campioni la partenza del solo render; per questo la tolleranza del confronto è 1 dB.
- Effetti di qualità (`EFFECTS` in `musica/instruments.py`): `make song NAME=prova_effetti` deve dire OK; il 27/11
  entro 0.29 dB. Misure fatte prima del codice:
  - un plugin mono (ACE EQ, ACE Delay) su traccia stereo: Ardour ne crea 2 copie, una per canale; il render fa lo
    stesso;
  - il sidechain di ACE Compressor riceve silenzio (`lv2render --in-ch 2`);
  - Ardour aggiorna le manopole automatizzate all'inizio di ogni blocco da 1024 campioni, valutando la retta in
    quel punto: una scaletta. `lv2render --auto` fa lo stesso a blocchi da 512;
  - Dragonfly sala e stanza hanno una modulazione che dipende da quando partono (la coda cambia forma, il livello
    resta entro 0.1-0.2 dB); plate, riflessioni e ACE Reverb danno sempre lo stesso identico risultato.
- Synth con le manopole e basso acido: `make song NAME=prova_synth` (ogni preset, risonanza e filtro in movimento,
  linea acida con scivolate e accenti) deve dire OK. Il 27/11 era entro 0.29 dB: il fruscio della "sabbia" è
  casuale e in Ardour il rumore parte da un altro punto, come per il basso di sempre. Misure:
  - il preset "basso" di `industrial_synth2` contro `industrial_synth` sullo stesso riff: livello -18.0 contro
    -17.9 dB, forme d'onda correlate al 99.2 %;
  - nell'acido, le note staccate ripartono (+6 dB in pochi ms), quelle scivolate no e l'altezza scorre da una
    nota all'altra.

  Le manopole di `synthvoice2` sono nuove funzioni nella libreria: `synthvoice` è rimasta identica, e `-O3` senza
  `-ffast-math` (faust2lv2) dà gli stessi calcoli. Prova: impronte delle canzoni già fatte invariate.
- Pan: `make song NAME=prova_pan` (posizioni fisse e un movimento) deve dire OK; il 27/11 entro 0.05 dB, anche nel
  confronto canale per canale (sinistra/destra, aggiunto in `musica/compare.py`). Il panner che Ardour mette sulle
  nostre tracce è "Stereo Balance": priorità 25 contro 20 di "Equal Power Stereo", lette dai moduli in
  `/usr/lib/ardour9/panners`; è la stessa regola con o senza interfaccia. Legge misurata: sinistra
  min(1, 2(1-a)), destra min(1, 2a).
- Strumenti General MIDI: `make song NAME=prova_gm` (suoni per alias, nome e numero, cambio di batteria, cambio
  di suono a metà) deve dire OK: il 27/11 entro 0.01 dB. Il file di eventi di `lv2render` accetta anche messaggi
  di 2 byte (riga "campione status dato1", il cambio di programma); i sequencer Lua mandano 2 byte quando il quarto
  numero è -1, con ordinamento stabile (a parità di istante: banco, programma, CC, note).
- Automazioni di volume (`musica/automation.py`): `make song NAME=prova_volume` (12 battute, ~40 s) prova fade del
  pezzo, volume di batteria e piano nel tempo, duck del basso; deve dire OK (27/11: entro 0.17 dB). Ardour di suo
  interpola il fader con una curva: il giro la forza a lineare (`set_interpolation (1)`) come nel render.
- Confronto A/B in Ardour: traccia di riferimento `renders/industrial.wav` (muta) contro le tracce dei plugin;
  esportare il mix e misurarlo con `uv run tools/levels.py <file.wav>`.
