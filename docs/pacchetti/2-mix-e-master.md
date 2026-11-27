# Pacchetto 2 — mix e master: suonare finito

Stato: da fare (spec del 27/11/2026). Si affina quando si inizia. Regole comuni: vedi
[l'indice dei pacchetti](README.md).

Obiettivo: le canzoni escono già "finite":
- equilibrate, con spazio comune;
- con il volume giusto per dove vanno (club o streaming);
- misurate con gli stessi numeri nel render e in Ardour;
- pronte da condividere.

| Punto | Cosa | Misura | Fatto |
| --- | --- | --- | --- |
| 2.1 | Gruppi (bus): batteria, musica, voci, con i loro effetti | medio | [ ] |
| 2.2 | Mandate: riverbero ed eco in comune, quantità per traccia e nel tempo | medio | [ ] |
| 2.3 | Catena del master: equalizzatore, compressore "colla", limitatore, obiettivo di volume | medio | [ ] |
| 2.4 | Misure: loudness (LUFS), picco vero, mono, bande, per sezione | piccolo | [ ] |
| 2.5 | Export per condividere: WAV 24 bit, FLAC, MP3, tracce separate | piccolo | [ ] |
| 2.6 | Confronto con un brano di riferimento scelto dall'utente | piccolo | [ ] |

## 2.1 Gruppi

- **Cosa ottieni.** Tracce raccolte in gruppi, per alzare, abbassare o trattare la batteria tutta insieme.
- **Partitura.** `s.group("Batteria", ["Kit", "808"], effects=[...])`; il fader del gruppo si automatizza come
  quello delle tracce.
- **Come.** In Ardour i gruppi sono bus con le uscite delle tracce collegate. Nel render si sommano le tracce del
  gruppo e si passano negli effetti del gruppo, poi nel master. Il confronto misura anche i gruppi.
- **Rischi.** L'ordine fader → gruppo → master dev'essere identico nei due posti.

## 2.2 Mandate

- **Cosa ottieni.** Un solo riverbero (ed eco) in comune che tiene insieme il mix. Ogni traccia ne manda quanto
  vuole, anche in modo diverso nel tempo.
- **Partitura.** `s.send_bus("Spazio", effects=[("sala", {...})])`, poi `piano.send("Spazio", -12)` e
  `voce.send_move("Spazio", ...)`.
- **Come.** In Ardour sono mandate aux (pre o post fader: si decide). Il livello della mandata si automatizza come
  il fader. Nel render, la somma pesata va all'effetto e poi al master.
- **Rischi.** Le mandate prima del fader vanno copiate esatte.

## 2.3 Catena del master

- **Cosa ottieni.** Il pezzo al volume giusto senza distorsioni brutte, scegliendo la destinazione: club (circa
  -9 LUFS) o streaming (-14 LUFS), con il picco vero sotto -1 dB.
- **Partitura.** `s.master(target="club")`, oppure valori a mano.
- **Come.**
  - Equalizzatore (ACE EQ), compressore "colla" (ACE Compressor) e limitatore.
  - Ardour non ha un limitatore ACE. Opzione preferita: un nostro limitatore Faust con lookahead, deterministico,
    che coincide al campione.
  - Il master di oggi (saturazione e tetto) resta come "colore".
  - Il guadagno per arrivare all'obiettivo si calcola sul render, come oggi il master.
- **Rischi.** Un limitatore con lookahead aggiunge ritardo: va compensato uguale nei due posti.

## 2.4 Misure

- **Cosa ottieni.** Nella tabella dei livelli compaiono anche:
  - la loudness integrata e quella a breve termine per sezione, in LUFS;
  - il picco vero;
  - la compatibilità mono (correlazione);
  - il bilancio tra le bande.

  Così si vede se il pezzo è pronto.
- **Come.** Si usa ffmpeg (filtro `ebur128`, già installato), oppure lo stesso calcolo in numpy. Le stesse misure
  si fanno sull'export di Ardour: devono coincidere entro 0,2 LU.

## 2.5 Export per condividere

- **Cosa ottieni.** `make song-export NAME=x` produce in `renders/<canzone>/condividi/`:
  - WAV 24 bit;
  - FLAC;
  - MP3 (lame, già installato);
  - le tracce e i gruppi separati.

  I file hanno la data nel nome.
- **Come.** Dal render, che è uguale ad Ardour, oppure dall'export di Ardour. Si decide all'inizio del punto.

## 2.6 Brano di riferimento

- **Cosa ottieni.** Metti un brano che ti piace in `riferimenti/` (fuori da git). Il giro confronta loudness e bande
  della tua canzone con quel brano, e la tabella dice dove ti scosti.
- **Come.** Usa le stesse misure del punto 2.4.

## Verifica del pacchetto

- `songs/prova_mix.py`, con gruppi, mandate, master con obiettivo ed export: `make song` OK e `make da-zero` OK.
- Il confronto tra render ed export copre anche gruppi e loudness.
- Le impronte delle canzoni già fatte sono invariate: le novità valgono solo per chi le usa.
