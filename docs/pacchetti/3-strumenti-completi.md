# Pacchetto 3 — strumenti completi

Stato: da fare (spec del 27/11/2026), dopo il pacchetto 1 perché ne usa le basi: catene di effetti, preset e
campionati. Si affina quando si inizia. Regole comuni: vedi [l'indice dei pacchetti](README.md).

Obiettivo: oltre ai suoni pronti di FluidR3 e delle librerie, strumenti **nostri** da modellare a piacere. Poi i
**tuoi** suoni (campioni e registrazioni) e voci migliori.

| Punto | Cosa | Misura | Fatto |
| --- | --- | --- | --- |
| 3.1 | Batteria elettronica nostra (sintetizzata, stile 808/909) con le sue manopole | medio | [ ] |
| 3.2 | Synth FM (campane, piano elettrico, bassi FM) e corde pizzicate | medio | [ ] |
| 3.3 | Transizioni: riser e discese di rumore, impatti, suoni al contrario | piccolo | [ ] |
| 3.4 | I tuoi campioni: una cartella di WAV diventa uno strumento | medio | [ ] |
| 3.5 | Tracce audio: registrazioni vere (voce, chitarra…) nel render e in Ardour | medio | [ ] |
| 3.6 | Voci: più voci, voce intonata sulle note | medio | [ ] |
| 3.7 | Brano vetrina 2 | piccolo | [ ] |

## 3.1 Batteria elettronica nostra

- **Cosa ottieni.** Cassa, rullante, clap, charleston metallici, tom, campanaccio e rimshot sintetizzati. Ogni suono
  ha le sue manopole:
  - cassa: intonazione, lunghezza, click;
  - rullante: quantità di rumore;
  - charleston: colore.

  A differenza della TR-808 campionata di FluidR3, qui ogni suono si modella.
- **Come.** Un plugin Faust (come il kit industrial), una nota per suono, parametri via CC e preset ("808", "909",
  "scura"). È nostro, quindi coincide al campione.
- **Partitura.** `s.track("Batteria", "drum_machine", preset="909")`; `hit("cassa", ...)`, `tune("cassa", t, ...)`.

## 3.2 Synth FM e corde pizzicate

- **Cosa ottieni.**
  - FM a 2-4 operatori: campane, piano elettrico "DX", bassi FM metallici.
  - Corde pizzicate (Karplus-Strong): arpe, chitarre sintetiche, plucks.
- **Come.** Plugin Faust con preset per nome, come il synth del pacchetto 1.

## 3.3 Transizioni

- **Cosa ottieni.** Riser e discese di rumore filtrato, impatti, piatti al contrario, alla lunghezza che serve (in
  battute) e intonati alla canzone. Il pacchetto 4 li mette da solo nei passaggi tra le sezioni.
- **Come.** Plugin Faust, oppure il kit industrial esteso, con durata e intonazione via note e controlli.

## 3.4 I tuoi campioni

- **Cosa ottieni.** Metti dei WAV in una cartella (`campioni/<nome>/`) e diventano uno strumento:
  - colpi singoli, uno per nota (in ordine di nome);
  - oppure strumento intonato, se dai la nota di riferimento.
- **Come.** Il giro genera un file `.sfz` per sfizz (punto 1.5). I campioni dell'utente stanno nel progetto o in
  una cartella indicata; licenza e origine nel README.
- **Rischi.** Formati, frequenze di campionamento e lunghezze diverse: conversione automatica a 48 kHz.

## 3.5 Tracce audio

- **Cosa ottieni.** Registrazioni vere nella canzone (la tua voce, una chitarra, un rumore registrato), con effetti,
  pan e volume nel tempo come le altre tracce.
- **Partitura.** `s.audio("Voce vera", "registrazioni/strofa.wav", at=s.at(16))`.
- **Come.**
  - Render: il file, convertito a 48 kHz, passa nella catena di effetti.
  - Ardour: traccia audio con la regione al punto giusto (Lua: importare il file nella sessione).
- **Rischi.** Ricampionamento: farlo una volta sola, uguale per render e sessione.

## 3.6 Voci

- **Cosa ottieni.**
  - Altre voci espeak: maschili, femminili, intonazioni.
  - Una voce che **canta** le note della partitura (intonazione per nota): semplice e robotica, adatta al genere.
  - Effetti voce da valutare (vocoder, formanti).
- **Come.** `musica/voice.py` genera un campione per parola e per altezza, oppure intona in tempo reale nel plugin.
  Si sceglie dopo una prova di qualità.
- **Rischi.** Quanti campioni generare, e quanto pesa il plugin.

## Verifica del pacchetto

- Per ogni punto una canzone di prova (`make song` OK, `make da-zero` OK).
- Le impronte delle canzoni già fatte sono invariate.
- La vetrina 2 la approva l'utente.
