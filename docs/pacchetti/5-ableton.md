# Pacchetto 5 — Ableton (sempre dopo)

Stato: solo dopo i pacchetti 1-4, se e quando serve (spec del 27/11/2026). Regola dell'utente: Ableton è sempre
secondario e nessuna scelta dei pacchetti 1-4 dipende da qui. Regole comuni: vedi
[l'indice dei pacchetti](README.md). Appunti già raccolti: [docs/ableton.md](../ableton.md).

Obiettivo: lo stesso giro verso Ableton (Windows o Mac), con la stessa garanzia: Ableton suona come il render.

| Punto | Cosa | Misura | Fatto |
| --- | --- | --- | --- |
| 5.1 | I nostri plugin Faust come VST3 | medio | [ ] |
| 5.2 | Strumenti campionati in Ableton (al posto di ACE Fluid Synth) | medio | [ ] |
| 5.3 | Il progetto Ableton: MIDI, automazioni, effetti | grande | [ ] |
| 5.4 | Verifica: export di Ableton contro il render | piccolo | [ ] |

## 5.1 Plugin come VST3

- Faust compila anche per altri formati (`faust2juce` → VST3, `faust2clap`, `faust2vst`). Da verificare quale
  formato regge Ableton sul computer dell'utente.
- La compilazione va fatta sul computer di Ableton, oppure in modo incrociato: si decide quando serve.
- Le correzioni fatte all'architettura LV2 (memoria, note a tempo di campione) vanno riverificate sul nuovo
  formato.

## 5.2 Strumenti campionati

- ACE Fluid Synth esiste solo in Ardour. In Ableton:
  - sfizz VST3, con librerie SFZ: quelle del punto 1.5, oppure FluidR3 convertito in SFZ;
  - oppure un altro lettore SF2.

  Va scelta l'opzione più vicina al suono di Ardour, misurata col confronto.

## 5.3 Il progetto Ableton

- Due strade, da scegliere:
  - generare il Live Set (`.als`, XML compresso), con tracce, plugin, regioni e automazioni;
  - consegnare MIDI, automazioni e istruzioni per un montaggio a mano.

  La prima è vero "solo script", ma va studiata.
- Le automazioni di volume, pan ed effetti diventano inviluppi di Ableton.

## 5.4 Verifica

- L'export di Ableton si confronta col render con lo stesso confronto di oggi (sezioni e bande), e le tolleranze
  vanno motivate come per FluidSynth.
