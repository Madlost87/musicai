# CLAUDE.md

Progetto musicale: canzoni scritte come codice Python, ascoltate subito, poi portate in Ardour come MIDI +
plugin (i nostri in Faust e quelli che vengono con Ardour). Ableton è sempre secondario: non guida le scelte,
si farà più avanti. L'utente parla italiano e lavora a orecchio: rispondi in italiano, con termini musicali
semplici, e fagli sentire ogni modifica.

## Giro di lavoro (canzoni nuove: `songs/<nome>.py`)

Claude scrive la musica; il passaggio in DAW è uno script uguale per tutte le canzoni (`musica/`, `tools/song.py`).

1. L'utente chiede una canzone o una modifica a parole ("bam più corti", "basso più cupo").
2. Scrivi/modifica `songs/<nome>.py`: una funzione `song()` che costruisce la **partitura** con `musica.Song`
   (tracce sugli strumenti della tavolozza: `kit`, `synth`, `voice`, `piano`, `gm` (128 suoni General MIDI:
   `sound=`), `gm_drums` (31 batterie: `kit=`), `acido` (basso 303: `slide()`); synth con `preset=` basso/pad/lead/pluck
   (`industrial_synth2`, senza preset il synth di sempre); `effects=[...]` (catalogo `EFFECTS`: riverberi, eco,
   eq, compressore) con `effect_move`; note, controlli, sezioni, volume nel
   tempo: `Track.fader/fade/duck`, `Song.fade_in/fade_out`; pan: `pan=`, `Track.pan/pan_move`). Esempi completi: `songs/sottopasso.py`,
   `songs/ferro_e_legno.py` (piano e automazioni). API: `musica/score.py`; cosa c'e' e come arriva in Ardour:
   tabella nel README (tienila aggiornata quando aggiungi una possibilita').
3. `make song-render NAME=<nome>`: render con gli stessi plugin della DAW + tabella dei livelli per traccia e
   sezione. Guardala **prima** di far ascoltare (la sezione che deve calare cala, la traccia suona dove deve,
   picco −1 dBFS). Se qualcosa non torna, correggi e rimisura.
4. Ascolto in background: `pw-play renders/<nome>/mix.wav` (run_in_background).
   **Finché l'utente non dà l'ok al pezzo si gira solo con 3-4** (lo ha chiesto lui: più leggero e veloce, ~1 min
   invece di ~2, e Ardour può restare aperto). Il render usa gli stessi plugin di Ardour: quello che sente è
   quello che suonerà la sessione.
5. Solo dopo l'ok (o se chiede la DAW): `make song NAME=<nome>` (MIDI, sessione Ardour, export, confronto: deve dire OK;
   si ferma se Ardour ha aperta quella canzone, che suonerebbe la versione vecchia: va chiuso prima, come sotto),
   poi **aprigli tu la sessione**: `make song-open NAME=<nome>` in background. Apri Ardour sempre con
   `make song-open`/`make ardour-open`, che prima di lanciarlo (`tools/ardour_audio.py`):
   - si fermano se c'e' gia' un Ardour aperto. Chiuderlo tocca all'utente, o a te se te lo chiede: prima verifica
     che non abbia modifiche da salvare (titolo della finestra senza `*`: `xdotool search --pid <pid>`, poi
     `xdotool getwindowname <id>`; nessun `<nome>.pending` nella cartella della sessione), poi `kill <pid>`;
   - rimettono il sistema audio **PulseAudio** nelle impostazioni di Ardour (che riparte con l'ultimo usato):
     passa da PipeWire, e le sessioni generate collegano il master a `system:playback_1/2`, le porte di quel
     sistema. Con ALSA Ardour si scontra con PipeWire e il computer resta muto, anche le altre app
     (`pactl info` dice "Default Sink: auto_null"; torna normale chiudendo Ardour);
   - caricano `build/ardour_fix.so`, che corregge un crash di Ardour 9.8 all'apertura (`tools/ardour_fix.cc`).
   Che suoni lo verifichi con `pactl list sink-inputs`: "Ardour" sull'uscita giusta, senza muto. Se compare
   comunque la finestra dell'audio: PulseAudio, poi Start (chiuderla chiude Ardour). Se Ardour crolla:
   `coredumpctl list` e `coredumpctl info <pid>` danno il punto esatto.
6. Riassumi cosa è cambiato e cosa resta da sentire a orecchio. Non dire che "suona bene": non lo hai sentito.

Dopo l'ok dell'utente il giro deve essere solo script: l'utente vuole dipendere da Claude solo per la fantasia.
Se cambi il giro comune (`musica/`, `tools/`, `Makefile`, plugin), rilancia `make da-zero NAME=<canzone che usa la
novità>`: sorgenti puliti, casa vuota (niente ~/.lv2, niente impostazioni di Ardour), deve dire OK. Niente
passaggi a mano fuori dagli script: se ne serve uno, va scritto in uno script.

Un suono che la tavolozza non ha = nuovo `.dsp` in `faust/` + una riga in `musica/instruments.py` (PALETTE),
oppure uno strumento che viene con Ardour: riga con l'URI del plugin e il suo `state` (es. il `.sf2` di ACE Fluid
Synth), che diventa un preset in `~/.lv2/musicaai_preset.lv2` caricato uguale dal render e da Ardour (vedi
`faust/README.md`). Poi vale per tutte le canzoni. Solo plugin LV2: il render (`build/lv2render`) suona solo
quelli. Plugin solo VST3/CLAP, come Surge XT, Ardour li aprirebbe ma il render no: niente garanzia render = Ardour.
Ce ne sono anche di collegabili: effetti ACE di Ardour, riverberi Dragonfly, ACE Reasonable Synth, sfizz (servono
librerie SFZ).

## Industrial (il pezzo nato prima del giro comune)

`sketches/industrial.py` è uno sketch numpy con i suoni scritti a mano; i plugin `industrial_*` lo rifanno
(verificati con `make ab` e `make ardour-test`). Per lui valgono ancora:
- `tools/export_midi.py` **rispecchia** il loop di `render()` dello sketch: se cambi arrangiamento, fraseggio, riff o
  guadagni nello sketch, aggiorna anche l'exporter e rilancia `make midi`;
- se cambia un suono nello sketch, aggiorna `faust/industrial.lib` e rilancia `make ab`.

## Regole

- Script Python come script `uv` autosufficienti (dipendenze nell'intestazione `# /// script`). Uscite in `renders/`.
- Prima di cambiare radicalmente un pezzo che l'utente ha approvato, salva la versione (es. `industrial_v1.py`).
- Mappa note (`docs/note-map.md`) e patto `velocity = volume × 127` valgono per partitura, MIDI e plugin.
- `faust/README.md` è il progetto dei plugin: tienilo allineato.
- Voci: `espeak-ng -v it -p 20 -s 150 -a 180`; i campioni si rigenerano se mancano (`samples/`, `samples/<nome>/`).
- Le sessioni Ardour in `renders/` sono generate: se l'utente le ha modificate e salvate, la ricostruzione le
  conserva con data e ora invece di cancellarle.

## Stato (27/11/2026, sera)

- **Giro comune fatto e verificato** con una seconda canzone (`songs/sottopasso.py`, 122 BPM, La minore, voce
  "su, giù, via"): un comando fa MIDI, plugin voce con le parole nuove, render, sessione Ardour (tracce con regioni
  MIDI, plugin, tempo, marcatori di sezione, master tarato sulla canzone, vista iniziale) ed export.
  Export di Ardour = render entro 0.11 dB per sezione e banda. Render ~1 min per 1:40 di canzone, giro completo ~2 min.
- Plugin (`faust/README.md`): kit + kit_fx, synth, voce (parole qualsiasi, un plugin `voce_<canzone>` per canzone),
  fx comune (riverbero + delay), master. Compilati con l'architettura LV2 di Faust corretta
  (`tools/patch_faust_lv2.py`: errore di memoria che faceva crollare Ardour, note a tempo di campione).
- Industrial: sessione `make ardour-test` entro ±0.7 dB dallo sketch. L'utente l'ha aperta in Ardour e suonata.
- Ardour con interfaccia: si apre senza crash (`ardour_fix.so`) e suona via PulseAudio (`ardour_audio.py`).
  L'utente ha sentito `sottopasso` in Ardour (27/11 pomeriggio): giro verificato anche a orecchio.
- Strumento di Ardour nel giro: `piano` = ACE Fluid Synth + FluidR3 (pianoforte General MIDI). Prima canzone
  mista: `songs/ferro_e_legno.py` (120 BPM, Re minore, pianoforte + kit, basso, voce "ferro, legno"). Giro
  completo OK: export entro 0.62 dB (tolleranza 1 dB per FluidSynth, note a blocchi di 64 campioni), sessione
  aperta in Ardour. L'utente non l'ha ancora commentata. Storia e scoperte in `docs/diario.md`.
- Pacchetto 1, punto 1.4 (27/11 sera): effetti di qualità (Dragonfly e ACE) in catena e nel tempo. `prova_effetti`
  entro 0.29 dB.
- Pacchetto 1, punto 1.3 (27/11 sera): `industrial_synth2` (manopole, preset) e `industrial_acid` (303, note
  legate = scivolata). `industrial_synth` intatto: le canzoni già fatte restano identiche. `prova_synth` entro 0.29 dB.
- Pacchetto 1, punto 1.2 (27/11 sera): pan = bilanciamento di Ardour (Stereo Balance, priorità più alta di
  Equal Power Stereo per le tracce stereo); il confronto misura anche sinistra e destra. `prova_pan` entro 0.05 dB.
- Pacchetto 1, punto 1.1 (27/11 sera): strumenti `gm` e `gm_drums` (FluidR3: 128 suoni, 31 batterie), catalogo
  `make catalogo-gm`; ogni cambio di suono porta il banco (vedi docs/note-map.md). `prova_gm` entro 0.01 dB,
  da-zero OK, impronte delle canzoni invariate. L'utente sta ascoltando il catalogo.
- Automazioni di volume (27/11 sera, piano dell'utente: 1 volume, 2 strumenti General MIDI, 3 pan, 4 effetti nel
  tempo): `musica/automation.py`. Punti (campione, guadagno) uguali nel render (numpy) e in Ardour (fader con
  interpolazione Linear e stato Play). Giro completo verificato con `songs/prova_volume.py` (export entro 0.17 dB).
  Messe in `ferro_e_legno`: batteria che entra crescendo, duck del basso, fade-out. Solo render (la sessione
  aperta in Ardour è quella di prima): da far sentire e rifare con `make song` dopo l'ok.
- Git: primo commit il 27/11 su `main`, chiesto dall'utente ("commit e push"). Commit e push solo quando lo
  chiede lui. Remoto: `origin` = https://github.com/Madlost87/musicai (pubblico: niente dati personali nei file;
  le librerie campionate e i render restano fuori da git).

## Prossimo passo (da qui si riparte)

1. Sentire il parere dell'utente su `ferro_e_legno` (pianoforte a −4 dB, duck del basso, batteria che cresce,
   fade-out) e sistemarla a orecchio; dopo l'ok `make song` (Ardour va chiuso prima).
2. **Piano di lavoro: `docs/pacchetti/`** (indice con lo stato, regole comuni "quando un punto è fatto", una spec
   per pacchetto: 1 primo pacchetto, 2 mix e master, 3 strumenti completi, 4 scrittura e arrangiamento,
   5 Ableton sempre dopo). Pacchetto completo = 1-4. **1.1-1.4 fatti (27/11): prossimo 1.5, gli strumenti campionati di qualità (sfizz)**, quando l'utente
   dà il via (ha chiesto di fermarsi e riferire a ogni passo grosso). A ogni punto fatto:
   casella nella spec, stato nell'indice, diario; se una prova smentisce la spec, si corregge la spec.
3. Prima canzone vera dell'utente con il giro comune (quando vuole: non serve aspettare i pacchetti). Spiegato
   all'utente: le canzoni nuove non hanno un "suono in Python" da tradurre, i suoni sono i plugin; uso diverso
   degli strumenti = solo la canzone; un carattere in più = manopola nuova che parte dal suono di oggi.
4. Facoltativo: portare industrial nel formato `songs/` (la partitura c'è già in `tools/export_midi.py`).
