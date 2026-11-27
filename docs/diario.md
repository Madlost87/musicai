# Diario del progetto

Cosa è stato deciso e scoperto, giorno per giorno. Lo stato attuale e il prossimo passo sono in `CLAUDE.md`.

## 26/11/2026 — dai primi giri al pezzo industrial

- Idea iniziale: un server MCP per comandare Ardour dalla chat. Scartata come prima strada: l'OSC di Ardour non crea
  tracce né scrive MIDI, e il ponte Lua sarebbe stato fragile. Scelto invece: **musica scritta come codice Python**,
  ascoltata subito, poi portata in DAW.
- `giro.py` (8 battute, FluidSynth), `techno.py` (2 minuti con pianoforte, FluidSynth): prime prove.
- `industrial.py`: techno industrial a 130 BPM sul fraseggio "tu-ki tu-ki bam bam", tutti i suoni sintetizzati.
  Evoluzione su richiesta dell'utente: esteso a 4 minuti; synth sabbioso aggiunto e poi abbassato di un'ottava
  (più cupo); bam resi uniformi (sempre sui tempi 3 e 4), poi meno graffianti e più bassi, poi più corti (0.17 s);
  riff del synth spezzato in frasi brevi con entrata graduale; voce campionata (espeak-ng) che dice la frase.
  La versione da 2 minuti senza synth è in `sketches/industrial_v1.py`.

## 27/11/2026 — repo, export MIDI, plugin del kit, prova in Ardour

- Repo organizzata (`sketches/`, `tools/`, `faust/`, `docs/`, Makefile). `make midi` esporta note, velocity e CC.
- Scelto Faust per portare i suoni nella DAW come plugin vivi, effetti compresi (richiesta dell'utente: riverbero,
  delay e rumble devono stare dentro, non ricreati nella DAW).
- Architettura LV2 di Faust: strumento polifonico **oppure** effetto, niente stadio di effetti dopo le voci, MIDI
  solo come CC → kit diviso in `industrial_kit` (32 voci, 5 uscite) + `industrial_kit_fx` (riverbero, rumble).
- `make ab`: confronto colpo per colpo plugin/sketch. Ha trovato due errori: rumore di Faust 4.8 dB più basso
  (uniforme invece che gaussiano, corretto ×√3) e normalizzazione del drone (3.9 misurata, non 3).
  Fx tarato sullo sketch: reverb return 1.75, rumble drive 1.18.
- `make ardour-test`: sessione Ardour senza interfaccia, export, confronto. Scoperte su Ardour 9.8:
  niente import di `.mid` senza interfaccia (note fornite da processori Lua generati), script Lua scartati oltre
  ~45 KB (eventi divisi in 4 processori), `ardour9-export` in crash in chiusura dopo aver scritto il file.
  Il kit in Ardour saturava (lo sketch normalizza, la DAW no): aggiunto volume d'uscita −16 dB all'fx.
  Risultato: entro ~1.5 dB dallo sketch per sezione e banda.
- L'utente ha ascoltato l'export del kit da Ardour e ha aperto la sessione con l'interfaccia: difficile
  (finestra del sistema audio, avviso 44.1 contro 48 kHz, note invisibili perche' suonate da script Lua) e
  Ardour e' crollato in chiusura. L'utente vuole un giro ripetibile per ogni canzone, con Claude solo per la musica.

## 27/11/2026 (pomeriggio) — synth, voce, master; pezzo intero in Ardour

- Plugin nuovi: `industrial_synth`, `industrial_voice` (campioni incorporati: `soundfile` non funziona in LV2),
  `industrial_fx` (riverbero + delay per synth e voce), `industrial_master`. `make ab` li confronta con lo sketch:
  identici (synth livelli uguali, voce forma d'onda al 99%, delay al centesimo di dB).
- Trovati e corretti due errori di Faust (`tools/patch_faust_lv2.py`): scrittura fuori memoria negli strumenti
  con piu' di 2 uscite (causa di tutti i crash di Ardour, anche dell'export e dell'interfaccia in chiusura) e
  note che partivano solo a inizio blocco (fino a 21 ms di ritardo).
- Scritto `tools/lv2render.c`, un mini-host LV2: ha mostrato che i plugin da soli erano identici allo sketch e che
  Ardour aggiungeva 3 dB (tracce con 4-5 uscite spalmate dal panner sul master: riportate a 2), e che il rumble
  si sommava in fase con la cassa (+2 dB di sub: polarita' invertita).
- Altre scoperte: `faust2lv2` parte con meta' delle voci dichiarate (kit 64 → 32 attive, synth e voce 16 → 8);
  export MIDI: il CC7 del synth duplicava il volume della velocity (ora CC7 = 127 fisso).
- Sessione Ardour: 48 kHz, tempo 130, note in regioni MIDI vere (bounce di sequencer Lua temporanei), master.
  Risultato: entro ±0.7 dB dallo sketch per sezione e banda, volume medio +0.1 dB.

## 27/11/2026 (sera) — giro comune per ogni canzone, provato con una seconda canzone

- Richiesta dell'utente: il giro deve valere per ogni canzone, con Claude solo per scrivere la musica.
- Nuovo formato: `songs/<nome>.py` costruisce solo la **partitura** (`musica.Song`: tracce sugli strumenti della
  tavolozza, note, controlli, sezioni). Tutto il resto e' `musica/` + `tools/song.py`, uguale per tutte:
  MIDI, voce, render, sessione Ardour, export, confronto (`make song NAME=<nome>`).
- Scelta chiave: il render da ascoltare lo fanno **gli stessi plugin** della DAW, fuori dalla DAW
  (`build/lv2render`). Niente piu' doppia scrittura (sketch numpy + plugin + exporter da tenere allineati):
  render e DAW coincidono per costruzione. Il master riceve i guadagni calcolati sulla canzone.
- Voce generica: `voxvoice` prende i campioni come argomenti; per ogni canzone `musica/voice.py` genera i campioni
  delle parole (espeak-ng) e compila un plugin `voce_<canzone>` (solo se qualcosa e' cambiato).
- Sessione: marcatori di arrangiamento per le sezioni (scritti nel file: la classe Location non e' usabile da Lua),
  parametri dei plugin dal tempo della canzone (`set_processor_param`), vista iniziale.
- Prova: `songs/sottopasso.py` (122 BPM, La minore, voce "su, giu', via", 50 battute). Primo tentativo fermo solo
  sul file della vista mancante (lo crea Ardour alla prima apertura: ora lo crea il giro). Poi un comando, ~2 min:
  export di Ardour = render entro 0.11 dB per sezione e banda; sessione caricata con 3 regioni, 5 sezioni, tempo 122.
- Sicurezza: ricostruire una sessione modificata e salvata in Ardour la conserva con data e ora.
- Makefile: i plugin si ricompilano solo se cambiano (prima ogni volta, 25 s).
- Apertura in Ardour di sottopasso: due crash identici (SIGFPE) subito dopo Start. Dal core dump
  (`coredumpctl info`): l'editor, a ogni movimento del mouse sulla timeline, calcola il cursore agganciato alla
  griglia dividendo per la risoluzione dell'orologio interno (`Temporal::_superclock_ticks_per_second`), che
  vale 0 finche' la sessione non e' caricata (la imposta solo `Temporal::reset()`, non `Temporal::init()`).
  Difetto di Ardour 9.8, non della sessione: industrial si era aperta solo perche' il mouse era fermo.
  Correzione: `tools/ardour_fix.cc` -> `build/ardour_fix.so`, caricato con LD_PRELOAD da `make song-open` e
  `make ardour-open`, imposta l'orologio a 282240000 (il valore di ogni sessione) all'avvio del processo.
- Sottopasso aperto in Ardour ma muto. Causa: Ardour ripartiva col sistema audio ALSA, rimasto dalle prime
  aperture (riparte sempre con l'ultimo scelto). ALSA chiede la scheda tutta per se': PipeWire la lascia (anche
  le altre app restano mute, `pactl info`: "Default Sink: auto_null"), ma Ardour non riesce ad aprirla per
  suonare ("Failed to acquire device: 'Audio0' Device or resource busy") e tiene solo l'ingresso.
  Correzione: `tools/ardour_audio.py`, lanciato da `make song-open` e `make ardour-open`, rimette PulseAudio
  nelle impostazioni di Ardour (copia delle vecchie accanto, `config.salvata_<data>`) e si ferma se un Ardour e'
  gia' aperto. Verifica: Ardour parte da solo senza la finestra dell'audio, il suo flusso "master" va agli
  altoparlanti, la scheda la tiene solo PipeWire.
- Stesso pomeriggio: `make song` si ferma se Ardour ha aperta la canzone da ricostruire (prima la sessione veniva
  rifatta sotto Ardour, che continuava a suonare la vecchia e, salvando, l'avrebbe sovrascritta). Provato con un
  finto Ardour: si ferma subito, senza toccare niente; con un'altra canzone aperta non blocca.

## 27/11/2026 (tardo pomeriggio) — uno strumento di Ardour nel giro: ferro_e_legno

- Richiesta dell'utente: una canzone che mescoli uno strumento già presente in Ardour con i nostri suoni.
  Ableton resta sempre in secondo piano. Scelto ACE Fluid Synth (FluidSynth, incluso in Ardour) con la
  raccolta FluidR3, già installata (soundfont-fluid), senza scaricare niente. Avevo iniziato con sfizz più un
  pianoforte SFZ scaricato (anche per Ableton): lasciato perdere su richiesta.
- `build/lv2render` ora regge plugin non nostri: worker eseguito subito, opzioni sui blocchi, porta
  freewheeling a 1, preset LV2 (`--preset`), uscite di messaggi collegate, `--ports` (porte lette da lilv:
  per i nostri plugin identiche alla lettura di prima, 0 differenze su 7 plugin).
- Il file `.sf2` sta nello stato del plugin: preset generato in `~/.lv2/musicaai_preset.lv2` ("musicaai piano"),
  usato dal render (`--preset`) e da Ardour (`new_plugin` col nome del preset; Lua controlla `last_preset`).
  Ardour carica il file in sottofondo: la costruzione aspetta 3 s, poi `check_states` verifica il salvataggio.
- Intonazione: FluidSynth del sistema dice "fluid_synth_set_sample_rate() is no longer supported", ma il La
  esce a 440.0 Hz sia a 48 sia a 44,1 kHz: messaggio innocuo.
- Export contro render: entro 0.16 dB, salvo +0.62 dB a 150-400 Hz nella pausa (battute 38-39, note gravi del
  pianoforte). Causa: FluidSynth mette le note su blocchi di 64 campioni contati da quando parte. Prova: il
  solo render con la partenza spostata di 37 campioni dà +0.86 dB nella battuta 38, con 1 s esatto 0.00.
  Tolleranza per il piano: 1 dB (`tolerance_db` nella tavolozza). Giro completo OK in ~2 min.
- `ferro_e_legno`: 120 BPM, Re minore, giro Rem-Sib-Fa-Do. Pianoforte da solo, poi kit e basso, pianoforte a
  contrattempo, pausa col pianoforte arpeggiato e la voce, finale pieno. Pianoforte a −4 dB, appena sotto la
  batteria nel groove; da sentire a orecchio.

## 27/11/2026 (sera) — automazioni di volume: fade, volume delle tracce, la cassa che schiaccia il basso

- Piano concordato con l'utente: 1 automazioni di volume, 2 strumenti General MIDI, 3 pan, 4 effetti nel tempo.
  Sua richiesta: tenere tutto tracciato (codice, comandi, documenti), Claude solo per la parte di fantasia.
- Partitura: `Track.fader(tick, dB)`, `Track.fade(da, a, dB, dB)`, `Track.duck(kit, "kick", dB, release)`,
  `Song.fade_in(battute)`, `Song.fade_out(battute)`. `musica/automation.py` ne fa punti (campione, guadagno):
  rampe con un punto ogni sedicesimo (lineari in dB), duck con discesa di 4 ms e risalita morbida, fade del
  pezzo tra -48 dB e 0 (poi silenzio). Il render li applica dopo l'effetto di ogni traccia e dopo il master.
- Ardour: stessi punti nell'automazione del fader (`amp():gain_control():alist()`), stato Play. Scoperta: Ardour
  interpola il fader con una curva (a meta' tra 1 e 0.5 da' 0.7208); `al:set_interpolation (1)` la rende lineare
  (0.75) e la sessione la salva come "Linear". Il nome simbolico dell'enum non esiste in Lua: si passa il numero.
- Verifica: `songs/prova_volume.py` nel giro completo, export entro 0.17 dB (senza le automazioni in Ardour la
  batteria della sezione b sarebbe stata 4.5 dB piu' forte). Il basso scende di 8.3 dB nei 30 ms dopo ogni cassa.
- `ferro_e_legno`: batteria che entra da -14 dB in 4 battute, duck del basso di 6 dB, fade-out di 2 battute. Solo
  render (regola dell'utente: la sessione Ardour si rifa' dopo il suo ok).
- Domanda dell'utente: dal suo ok al render in poi, il giro e' solo script? Prova piu' severa possibile, ora
  un comando: `make da-zero NAME=<canzone>` (`tools/da_zero.sh`). Copia i soli sorgenti (niente build/, renders/,
  midi/, plugin compilati) in una cartella nuova, HOME vuota (niente ~/.lv2 con plugin e preset, niente
  impostazioni di Ardour), stessa cache di uv, poi soltanto `make song`. Con ferro_e_legno: architettura Faust
  corretta, 6 plugin compilati, voce, render (stessi valori del progetto vero), sessione col piano di Ardour,
  export, confronto: OK in 234 s. Unico passo fuori dagli script, solo su un computer nuovo: alla prima apertura
  con l'interfaccia, Ardour chiede le sue impostazioni iniziali.
- Piano verso il pacchetto completo, chiesto dall'utente: spec in `docs/pacchetti/`. Indice con stato e regole
  comuni; pacchetto 1 dettagliato (General MIDI, pan, synth con carattere, effetti di qualità, campionati sfizz,
  brano vetrina); 2 mix e master; 3 strumenti completi; 4 scrittura e arrangiamento; 5 Ableton, sempre dopo.
  Criterio comune "le canzoni già fatte non cambiano": il render è ripetibile bit per bit (prova_volume due volte,
  stesse impronte sha256 per mix e tracce), quindi si controlla con l'impronta di `mix.wav`.

## 27/11/2026 (sera) — pacchetto 1, punto 1.1: strumenti General MIDI

- Strumenti `gm` (128 suoni) e `gm_drums` (31 batterie) di FluidR3 con ACE Fluid Synth, stesso preset del piano.
  `musica/gm.py`: nomi letti dall'indice del file .sf2 (solo il blocco pdta, non i 148 MB di campioni), alias
  italiani, mappa batteria General MIDI con nomi italiani, proposte per i nomi sbagliati.
  Partitura: `sound=` / `kit=` in `Song.track`, `Track.switch`, `hit()` anche per `gm_drums`.
- Cambio di suono = banco (CC0, CC32) + cambio di programma, all'inizio, a ogni switch e a ogni sezione (ACE Fluid
  Synth non salva il programma nello stato). Messaggi di 2 byte: `lv2render` legge righe da 3 o 4 numeri; i
  sequencer Lua mandano 2 byte e ordinano in modo stabile. `midi.check_programs` rilegge i .mid e controlla.
- Scoperta: senza il banco scritto, Ardour non suonava la batteria scelta (sempre come la Standard) mentre il
  render si'. Prima pista sbagliata: i picchi sulle altezze delle note sembravano "una chitarra al posto della
  batteria", ma anche la cassa della TR-808 e' intonata. Una spia Lua nella sessione non stampa durante l'export.
  Prova risolutiva: con banco 128 esplicito (CC0 = 1, CC32 = 0) Ardour e render coincidono a 0.00 dB (sonda
  TR-808 -> Jazz -> TR-808); per il render, banco o no, la batteria non cambiava. Gli strumenti normali andavano
  gia' (0.00 dB). Prova completa `prova_gm`: entro 0.01 dB.
- Catalogo `make catalogo-gm`: 481 s, `renders/catalogo_gm/elenco.txt` con tempi, nomi, alias e livelli (la
  TR-808 e' ~10 dB piu' forte della Standard). Memoria: ogni traccia FluidR3 carica la sua copia del file
  (~150 MB); in Ardour la costruzione aspetta 2 s + 1 s per traccia prima di salvare.

## 27/11/2026 (sera) — pacchetto 1, punto 1.2: pan

- Partitura: `pan=` in `Song.track` (posizione fissa, -1 .. +1), `Track.pan(tick, pos)`, `Track.pan_move(...)`.
  Render: guadagni sinistra/destra campione per campione dopo il fader; Ardour: valore fisso o automazione del
  pan (`pan_azimuth_control`, Linear, Play).
- Sonde in Ardour (generatori Lua con un tono a sinistra e uno a destra, export, ampiezze lette con la FFT):
  - nelle sessioni costruite senza interfaccia le tracce non salvano un panner e la "larghezza" vale 0: c'era il
    timore che Ardour con l'interfaccia creasse un panner "Equal Power Stereo" con larghezza 0 (tutto mono);
  - i moduli di panner (letti con un programmino C++ dal loro descrittore) dicono: per 2 ingressi e 2 uscite
    "Stereo Balance" ha priorità 25, "Equal Power Stereo" 20. Vince il bilanciamento, con la stessa regola con o
    senza interfaccia, e la larghezza non c'entra: nessuna sorpresa mono;
  - legge misurata ad azimut 0, 0.1, 0.25, 0.75: sinistra = min(1, 2(1-a)), destra = min(1, 2a), nessun passaggio
    tra i canali.
- Il confronto ora misura anche sinistra e destra separate (prima solo la somma mono: un pan sbagliato gli
  sarebbe sfuggito). Gli export già fatti coincidono col render canale per canale (livelli e correlazione).
- Verifica: `prova_pan` entro 0.05 dB (sinistra/destra entro 0.02).

## 27/11/2026 (sera) — pacchetto 1, punto 1.3: synth con carattere e basso acido

- Vincolo: sottopasso e ferro_e_legno usano il synth e devono restare identiche bit per bit. faust2lv2 compila con
  `-O3` senza `-ffast-math`, quindi una funzione non toccata dà gli stessi calcoli: `synthvoice` resta com'era,
  le manopole stanno in una voce nuova, `synthvoice2`, con l'interfaccia `synth2ui`, in `faust/industrial.lib`.
- `industrial_synth2` (32 voci, 16 attive): valori di partenza che ricalcano il basso di sempre. Sullo stesso
  riff: -18.0 contro -17.9 dB, forme d'onda correlate al 99.2 %. Manopole: forma, stonatura, unisono, larghezza,
  sub, risonanza (CC71), pendenza 12/24 dB, inviluppo e decadimento del filtro, attacco (CC73), decadimento,
  sostegno, rilascio (CC72), sabbia, spinta, tono, scivolata, accento, mandate. Preset in
  `musica/instruments.py`: basso, pad, lead, pluck. Nella partitura: `preset=`; senza, il synth di sempre.
- `industrial_acid`: stessa voce con una voce sola (nvoices 2, faust2lv2 ne attiva la meta') e i valori del 303:
  filtro moog a 24 dB, risonanza 0.8, inviluppo 3.5 ottave, accento, scivolata 60 ms.
  Scoperta nell'architettura LV2: quando tutte le voci sono occupate, la nota nuova "ruba" la voce con
  voice_off + voice_on nello stesso istante. Il gate non scende, quindi niente ripartenza. Con una voce sola
  sono le note legate dei synth monofonici: `Track.slide` allunga la nota prima di 10 tick, e la voce fa
  scivolare l'altezza (`f` segue `freq` con una costante di tempo, e salta solo a ogni nuova nota).
  Misurato: nota staccata +6 dB in pochi ms, nota scivolata nessuna ripartenza e altezza che scorre Re3 -> Do3.
- `prova_synth` (vetrina, una sezione per suono): render = Ardour entro 0.29 dB (fruscio casuale della sabbia).

## 27/11/2026 (sera tardi) — pacchetto 1, punto 1.4: effetti di qualità

- Catalogo `EFFECTS` (`musica/instruments.py`): sala, stanza, plate, riflessioni (Dragonfly), riverbero, eco, eq,
  compressore (ACE di Ardour), con alias italiani delle manopole; l'eco in sedicesimi (millisecondi dal tempo
  della canzone). Partitura: `effects=[...]` nella traccia, `effect_move` / `effect` per le manopole nel tempo.
  La catena va dopo strumento ed effetto della tavolozza, prima del fader.
- Sonde prima del codice:
  - riverberi suonati con partenze diverse di 777 campioni: plate, riflessioni e ACE Reverb identici; sala e
    stanza no (modulazione: coda diversa, livello entro 0.2 dB). Anche senza modulazione la stanza resta un po'
    variabile: modulazione lasciata, fa parte del suono;
  - ACE EQ (mono) su traccia stereo: Ardour crea 2 copie, una per canale (entrambi i canali a -6 dB);
  - automazione di una manopola (il "secco" del plate su un segnale costante): Ardour aggiorna il valore a ogni
    blocco da 1024 campioni, valutando la retta all'inizio del blocco.
- `lv2render`: `--auto simbolo=punti` (valore aggiornato all'inizio di ogni blocco) e `--in-ch` (ingressi in piu'
  a silenzio). Render: i plugin mono si suonano una volta per canale. Ardour: `LuaAPI.plugin_automation`,
  interpolazione Linear, stato Play.
- `prova_effetti`: render = Ardour entro 0.29 dB (sala/stanza e FluidSynth), con effetti che spostano il livello
  di diversi dB: un effetto o un'automazione mancante in Ardour si vedrebbe.
