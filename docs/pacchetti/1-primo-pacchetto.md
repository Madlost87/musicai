# Pacchetto 1 — tanti suoni, spazio, carattere

Stato: da 1.1 a 1.4 fatti il 27/11/2026, in attesa dell'ascolto dell'utente; prossimo 1.5. Regole comuni e
"quando un punto è fatto": vedi [l'indice dei pacchetti](README.md).

Obiettivo: passare da 4 strumenti a un pacchetto ampio e con carattere techno, che suoni uguale nel render e in
Ardour. Alla fine un brano vetrina che usa tutto.

| Punto | Cosa | Misura | Fatto |
| --- | --- | --- | --- |
| 1.1 | Strumenti General MIDI: 128 suoni e 31 batterie di FluidR3, più un catalogo da ascoltare | piccolo | [x] 27/11 |
| 1.2 | Pan: tracce tra sinistra e destra, anche in movimento | piccolo | [x] 27/11 |
| 1.3 | Synth con carattere: forme d'onda, filtro risonante, pad, lead, pizzicati, basso acido | medio | [x] 27/11 |
| 1.4 | Effetti di qualità: riverberi veri, eco, equalizzatore, compressore, effetti che cambiano nel tempo | medio | [x] 27/11 |
| 1.5 | Strumenti campionati di qualità: pianoforte da concerto e orchestra (sfizz) | medio | [ ] |
| 1.6 | Brano vetrina | piccolo | [ ] |

---

## 1.1 Strumenti General MIDI

**Cosa ottieni.** Tutti i suoni di FluidR3 con lo stesso plugin del pianoforte (ACE Fluid Synth, già verificato
nel giro):
- 128 strumenti: tastiere, percussioni intonate, organi, chitarre, bassi, archi, cori, ottoni, ance, flauti, synth,
  strumenti etnici, effetti sonori;
- 31 batterie: Standard, Room, Power, Electronic, TR-808, Jazz, Brush, Orchestra.

C'è anche un **catalogo da ascoltare**, per scegliere i suoni a orecchio.

**Nella partitura.**
```python
archi = s.track("Archi", "gm", sound="Strings")          # nome come in FluidR3, oppure il numero 0-127
pad = s.track("Pad", "gm", sound="pad caldo")            # alias italiani per i suoni più usati
bat = s.track("808", "gm_drums", kit="TR-808")           # batterie: nome del kit o numero
bat.hit("cassa", s.at(0))
bat.hit("rullante", s.at(0, 4))                          # mappa batteria General MIDI con nomi italiani
```
`"piano"` resta com'è (è il suono 0): le canzoni già fatte non cambiano.

**Come.**
- Nella tavolozza ci sono due strumenti nuovi, `gm` e `gm_drums`: usano ACE Fluid Synth con lo stesso preset di
  FluidR3 di `piano`, e il suono si sceglie col cambio di programma MIDI. I nomi si leggono dal file `.sf2`, così
  l'elenco è sempre vero; in più ci sono alias italiani, elencati in `docs/note-map.md`.
- ACE Fluid Synth non salva nel suo stato il programma scelto: salva solo `sf2file` e `tuning`, verificato il 27/11.
  Il cambio di programma va quindi all'inizio e a ogni sezione: così, partendo da un marcatore in Ardour, suona
  lo strumento giusto.
- Il cambio di programma è un messaggio MIDI di 2 byte. Oggi il file di eventi di `lv2render` e i sequencer Lua
  di `musica/ardour.py` mandano sempre 3 byte: vanno accettati anche 2 byte (riga "campione status dato1").
  Nei `.mid` di `midi/<canzone>/` il cambio di programma c'è, così servono anche ad altre DAW.
- Batterie: canale 10 (indice 9), dove FluidSynth usa i kit (banco 128); il programma è il numero del kit. La mappa
  è quella General MIDI (note 35-81), con nomi italiani: cassa, rullante, clap, charleston chiuso, aperto e a
  pedale, tom, crash, ride, campanaccio, tamburello…
- I suoni hanno volumi diversi tra loro: si regolano con il livello della traccia (`plugin={"level": dB}`) o col
  fader. Il catalogo li misura.
- Catalogo: `make catalogo-gm` crea `renders/catalogo_gm.wav` (ogni suono 3 secondi su una frase breve, poi le
  batterie) e `renders/catalogo_gm.txt` (minuto:secondo → nome del suono).

**Verifica.**
- `songs/prova_gm.py`, con un suono per famiglia, la TR-808, la Standard e cambi di sezione: `make song` OK e
  `make da-zero` OK.
- I `.mid` generati hanno il cambio di programma a ogni sezione (controllo automatico nel giro).
- Le impronte di `sottopasso` e `ferro_e_legno` sono invariate.
- L'utente ascolta il catalogo.

**Rischi e decisioni aperte.**
- Qualità: fiati e ottoni da soli suonano "da General MIDI". Per quelli c'è il punto 1.5.
- Ardour dovrebbe mostrare i nomi dei suoni, perché il plugin li pubblica: da verificare a occhio.
- FluidSynth mette le note su blocchi di 64 campioni: tolleranza del confronto 1 dB, già motivata nel diario.

**Esito (27/11/2026).** Fatto come sopra, con una correzione alla spec: ogni cambio di suono porta anche il
**banco** (CC0 e CC32, prima del programma): 0 per i suoni, 128 per le batterie (CC0 = 1, CC32 = 0). Senza, in
Ardour le batterie non uscivano quelle scelte, mentre gli strumenti normali sì (dettagli nel diario).

Verifiche:
- `prova_gm`: export entro 0.01 dB;
- `make da-zero NAME=prova_gm`: OK;
- impronte di `sottopasso` e `ferro_e_legno` identiche, 9 file su 9;
- `midi.check_programs` controlla i `.mid` a ogni giro;
- catalogo pronto (`make catalogo-gm`, 481 s).

Restano da fare l'ascolto dell'utente e il controllo a occhio dei nomi dei suoni in Ardour.

---

## 1.2 Pan

**Cosa ottieni.** Ogni traccia al suo posto tra sinistra e destra, e anche movimenti: un charleston che passa da
una parte all'altra, un pad che si sposta.

**Nella partitura.**
```python
archi = s.track("Archi", "gm", sound="Strings", pan=-0.4)   # -1 sinistra, 0 centro, +1 destra
hat.pan_move(s.at(16), s.at(24), -0.6, 0.6)                 # movimento nel tempo
```

**Come.**
- In Ardour, una traccia con 2 uscite verso il master stereo usa il panner "Equal Power Stereo" (posizione e
  larghezza). Da verificare con una prova prima del codice: sessione con un segnale noto, posizioni 0, ¼, ½, ¾ e 1,
  export, guadagni misurati a sinistra e a destra. Poi la stessa formula va nel render.
- I movimenti sono automazioni del pan (`pan_azimuth_control()`), con gli stessi punti del render e
  l'interpolazione lineare forzata come per il fader (`musica/automation.py`).
- Il confronto oggi misura livelli e bande: va aggiunto il confronto tra sinistra e destra, così un pan sbagliato
  si vede.

**Verifica.**
- `songs/prova_pan.py`, con posizioni fisse e un movimento: `make song` OK, anche nel confronto sinistra/destra.
- Le impronte delle canzoni già fatte sono invariate.
- `make da-zero` OK.

**Rischi e decisioni aperte.**
- La legge del pan va copiata esatta.
- Batteria ed effetti hanno già un loro stereo: il pan sposta l'immagine intera, non la stringe.

**Esito (27/11/2026).** Fatto, con una correzione alla spec. Il panner non è "Equal Power Stereo": per le tracce
stereo Ardour sceglie **"Stereo Balance"**, con priorità 25 contro 20, sia con l'interfaccia sia senza. Il pan è
quindi un **bilanciamento**:
- verso sinistra si abbassa il canale destro (a -1 resta solo il sinistro), verso destra il contrario;
- non c'è larghezza;
- legge misurata: sinistra = min(1, 2(1-a)), destra = min(1, 2a).

Partitura: `pan=` nella traccia, `Track.pan`, `Track.pan_move`. Il confronto misura anche sinistra e destra.

Verifiche:
- `prova_pan`: entro 0.05 dB, sinistra/destra entro 0.02;
- `make da-zero NAME=prova_pan`: OK;
- impronte delle canzoni già fatte identiche, 9 su 9.

Se un giorno servisse il pan "vero" di un suono stereo (spostarlo senza perdere un canale), si può imporre a una
traccia il panner Equal Power Stereo (`user-panner` nella sessione), con posizione e larghezza: va misurato come
questo.

---

## 1.3 Synth con carattere

**Cosa ottieni.** Il basso di oggi diventa un synth versatile: bassi più scuri o più brillanti, pad larghi e lenti,
lead, suoni pizzicati. In più c'è un **basso acido** alla 303, il suono tipico della techno.

**Nella partitura.**
```python
pad = s.track("Pad", "synth", preset="pad")        # preset per nome: basso (quello di oggi), pad, lead, pluck
pad.resonance(s.at(8), 0.7)                        # movimenti come per il filtro (cutoff) di oggi
acido = s.track("Acido", "acido")                  # basso acido monofonico
acido.play(t, nota, durata, 0.95)                  # forza alta = accento (filtro più aperto)
acido.slide(t, nota, durata)                       # nota legata alla precedente: ci scivola sopra
```

**Come.**
- Manopole nuove in `industrial_synth` (`faust/industrial.lib`, `synthvoice`), tutte col valore di partenza che
  riproduce il suono di oggi:
  - forma d'onda (dente di sega ↔ quadra);
  - risonanza;
  - inviluppo del filtro (quantità e decadimento);
  - attacco e rilascio;
  - unisono (numero di voci e quanto sono stonate tra loro) e larghezza stereo;
  - sub-oscillatore.

  Dove esistono si usano i controlli MIDI standard: CC71 risonanza, CC72 rilascio, CC73 attacco, CC74 filtro
  (quest'ultimo c'è già).
- Un preset è un insieme di valori delle manopole, definito in `musica/instruments.py` e scelto per nome.
- Polifonia per i pad: 16 voci attive, quindi 32 dichiarate, perché faust2lv2 ne attiva la metà.
- Basso acido: è uno strumento a parte, monofonico. La scivolata vuole una voce sola che cambia nota senza
  ripartire. Da verificare come l'architettura LV2 di Faust gestisce una voce e le note legate. In alternativa la
  scivolata la decide la partitura (CC65 portamento sulle note legate), che è anche più prevedibile.

**Verifica.**
- Le impronte di `sottopasso` e `ferro_e_legno` sono invariate: è la prova che i valori di partenza danno il suono
  di oggi.
- `songs/prova_synth.py`, con ogni preset, movimenti di risonanza e filtro e una linea acida: `make song` OK e
  `make da-zero` OK.
- L'utente ascolta i preset.

**Rischi e decisioni aperte.**
- Il suono si decide a orecchio, quindi servono più giri di ascolto.
- Il basso acido è la parte più nuova.

**Esito (27/11/2026).** Fatto, con due scelte diverse dalla spec, entrambe per non toccare le canzoni già fatte:
- le manopole non sono in `industrial_synth`, che resta identico, ma in un **plugin nuovo**, `industrial_synth2`,
  con la voce `synthvoice2`. Il suo punto di partenza ricalca il basso di sempre: sullo stesso riff -18.0 contro
  -17.9 dB, correlazione 99.2 %;
- nella partitura `preset=` sceglie il synth nuovo; senza preset resta quello di sempre.

Basso acido: plugin `industrial_acid`, una voce sola. Per la scivolata non serve il CC65: bastano le note legate,
perché l'architettura LV2 "ruba" la voce senza ripartire (dettagli nel diario).

Verifiche:
- `prova_synth`: entro 0.29 dB (fruscio casuale della sabbia);
- `make da-zero NAME=prova_synth`: OK;
- impronte delle canzoni già fatte identiche, 9 su 9, anche dopo aver ricompilato tutti i plugin.

Restano da fare l'ascolto dell'utente (i preset si regolano a orecchio) e, se servono, altri preset.

---

## 1.4 Effetti di qualità

**Cosa ottieni.**
- Riverberi veri (sala, stanza, plate), eco, equalizzatore e compressore, su qualsiasi traccia.
- Effetti che cambiano nel tempo: il riverbero che cresce nella pausa, l'eco solo su una parola.

**Nella partitura.**
```python
piano = s.track("Piano", "piano", effects=[("sala", {"mix": 25}), ("eq", {"bassi": -3})])
piano.effect_move("sala", "mix", s.at(32), s.at(40), 25, 60)     # il riverbero cresce nella pausa
```

**Come.**
- Catalogo con nomi italiani, solo plugin LV2 già sul computer:

  | Nome | Plugin | URI |
  | --- | --- | --- |
  | sala | Dragonfly Hall | `https://github.com/michaelwillis/dragonfly-reverb` |
  | stanza | Dragonfly Room | `urn:dragonfly:room` |
  | plate | Dragonfly Plate | `urn:dragonfly:plate` |
  | prime riflessioni | Dragonfly Early Reflections | `urn:dragonfly:early` |
  | eco | ACE Delay | `urn:ardour:a-delay` |
  | eq | ACE EQ | `urn:ardour:a-eq` |
  | compressore | ACE Compressor | `urn:ardour:a-comp#stereo` |
  | riverbero semplice | ACE Reverb | `urn:ardour:a-reverb` |

  Restano disponibili anche i nostri effetti Faust.
- L'effetto della tavolozza diventa una catena, cioè una lista: `lv2render` suona gli effetti uno dopo l'altro e
  Ardour li mette in quell'ordine, prima del fader. I nomi dei parametri si leggono con `lv2render --ports`.
- Effetti che cambiano nel tempo:
  - in Ardour, automazione del parametro del plugin, con gli stessi punti, interpolazione lineare e stato Play;
  - nel render, `lv2render` deve poter cambiare il valore durante il pezzo (`--auto simbolo=file`).

  Da verificare prima del codice: come Ardour applica l'automazione dei plugin (una volta per blocco, o spezzando
  il blocco sui punti?), per fare lo stesso nel render.
- Determinismo: un riverbero con modulazione può dipendere da quando il plugin parte, come FluidSynth. Si fa una
  prova come per il pianoforte; se serve, modulazione a zero oppure una tolleranza motivata.

**Verifica.**
- `songs/prova_effetti.py`, con ogni effetto, una catena e due automazioni: `make song` OK e `make da-zero` OK.
- Le impronte delle canzoni già fatte sono invariate.

**Rischi e decisioni aperte.**
- Tempi dell'automazione dei plugin in Ardour.
- Modulazioni dei riverberi.
- Quanti effetti per traccia prima che il render diventi lento: si misura.

**Esito (27/11/2026).** Fatto come sopra; le misure fatte prima del codice (dettagli nel diario):
- **eco ed eq di Ardour sono mono**: Ardour ne crea due copie, una per canale, e il render lo stesso;
- **il compressore** ha un ingresso di sidechain, che riceve silenzio;
- **le manopole automatizzate** Ardour le aggiorna a blocchi da 1024 campioni (a scaletta), il render a blocchi
  da 512;
- **sala e stanza** hanno una modulazione che dipende da quando partono: la coda cambia forma, il livello no.
  Lasciata, perché fa parte del loro suono.

L'eco si regola in **sedicesimi**, convertiti in millisecondi col tempo della canzone: in `lv2render` l'eco non
ha il tempo dell'host.

Verifiche:
- `prova_effetti` (tutti gli effetti, due catene, tre automazioni): entro 0.29 dB;
- `make da-zero NAME=prova_effetti`: OK;
- impronte delle canzoni già fatte identiche, 9 su 9.

Il render resta veloce: 13 s per 24 s di musica con 9 effetti.

---

## 1.5 Strumenti campionati di qualità (sfizz)

**Cosa ottieni.** Per gli strumenti che contano di più, suoni migliori di FluidR3:
- un pianoforte da concerto: Salamander, uno Yamaha C5 con 16 dinamiche;
- un'orchestra, con archi, fiati e percussioni registrati.

**Nella partitura.**
```python
s.track("Piano", "piano_concerto")
s.track("Violini", "orchestra", sound="violini")
```

**Come.**
- sfizz è LV2 (`http://sfztools.github.io/sfizz`) e il file va nella proprietà `sfizz:sfzfile`. Lo schema è lo
  stesso di ACE Fluid Synth: preset, attesa del caricamento, `check_states`. `lv2render` ha già quello che sfizz
  chiede: worker, dimensione dei blocchi, freewheeling.
- Librerie: `make librerie` le scarica in una cache fuori dal progetto (`~/.cache/musicaai/librerie`) e ne
  controlla l'impronta sha256, come fa uv con i pacchetti Python. `make da-zero` riusa la cache. Licenze e crediti
  vanno nel README.
- Librerie candidate (da confermare all'inizio del punto):
  - Salamander Grand Piano V3: CC-BY 3.0, FLAC 707 MiB (freepats.zenvoid.org, sfzinstruments);
  - Upright Piano KW: CC0, 32 MiB;
  - VSCO-2 Community Edition: CC0, orchestra, dimensione da verificare;
  - VCSL: CC0.

**Verifica.**
- `songs/prova_campioni.py`: `make song` OK e `make da-zero` OK.
- L'utente confronta a orecchio con FluidR3.

**Rischi e decisioni aperte.**
- Dimensioni e download.
- sfizz legge i campioni dal disco mentre suona: in Ardour dal vivo va bene, mentre render ed export lavorano fuori
  tempo reale e aspettano il disco.
- Le librerie CC-BY vogliono i crediti.

---

## 1.6 Brano vetrina

**Cosa ottieni.** Un brano di 2-3 minuti che usa tutto il pacchetto:
- strumenti General MIDI (archi, pad, coro) e la TR-808;
- il synth nei suoi preset (acido, pad, lead);
- pan e movimenti, effetti e automazioni;
- un campionato di qualità;
- volume nel tempo.

Ti fa sentire cosa hai a disposizione, e resta come prova che tutto funziona.

**Verifica.** L'utente lo ascolta e lo approva; poi `make song` OK e `make da-zero` OK.
