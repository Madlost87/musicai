# Appunti per Ableton Live (più avanti)

Non urgente: il giro principale è su Linux con Ardour. Qui ci sono le differenze da gestire quando si passa ad Ableton.

## Vincolo principale

Ableton **non gira su Linux**. Serve un computer Windows o Mac. Wine non è supportato ufficialmente
e con l'audio in tempo reale di solito dà problemi: non ci contare.

## Cosa si porta così com'è

- `midi/industrial_kit.mid`, `industrial_voce.mid`, `industrial_synth.mid`: un file per traccia, si trascinano su tracce MIDI.
  Note e velocity arrivano intatte. Tempo del progetto: **130 BPM**.
- `samples/voce_*.wav`: i campioni della voce.
- `midi/automazioni.csv`: i movimenti di sezione.

## Strumenti

| Parte | In Ableton |
| --- | --- |
| Kit | Drum Rack: le note 36–51 sono già i 16 pad (C1–D#2), vedi [note-map.md](note-map.md) |
| Voce | Drum Rack o tre Simpler sulle note 48–50 |
| Synth | il plugin Faust in formato VST3/AU (sotto); in alternativa ricrearlo in Vital o Serum |

Nei pad/Simpler impostare la velocity a volume lineare (Vel → Vol al 100%), così vale il patto `ampiezza = velocity / 127`.

## Plugin Faust per Ableton

Lo stesso `.dsp` usato per LV2 si compila per Ableton, ma **sul Mac o sul PC**:

- `faust2juce` → genera un progetto JUCE → si compila in **VST3** (Windows, Mac) e **AU** (Mac).
  Richiede JUCE e il compilatore della piattaforma (Xcode su Mac, Visual Studio su Windows).
- Alternativa senza compilare: lo stesso codice si può adattare a Max for Live (serve Ableton Suite).

Da verificare quando ci si arriva: la versione di Faust e di JUCE compatibili, e se la manopola BPM
può leggere il tempo di Ableton (in VST3 di solito sì).

## Automazioni

Non contare sui CC dentro i file MIDI importati: ridisegnare i movimenti nelle corsie di automazione
di Arrangement View partendo da `midi/automazioni.csv` (riverbero dei breakdown, filtro del synth,
entrata graduale, dissolvenza finale).

## Audio di riferimento e warp

Se importi `renders/industrial.wav` come riferimento: controlla che il **warp sia spento** o a 130 BPM,
altrimenti Ableton lo può stirare e non combacia più con il MIDI.

## Comando diretto da Claude

Per Ableton esistono server MCP della community che permettono a Claude di pilotare Live dalla chat
(creare tracce, clip, note). Non ancora verificati: da valutare quando si lavora sul Mac/PC.
