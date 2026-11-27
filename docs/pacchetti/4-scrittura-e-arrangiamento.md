# Pacchetto 4 — scrittura e arrangiamento

Stato: da fare (spec del 27/11/2026). Si può fare prima o dopo il 2. Regole comuni: vedi
[l'indice dei pacchetti](README.md).

Obiettivo: strumenti nella partitura che rendono le canzoni più ricche e più veloci da scrivere e modificare.
Le modifiche a parole ("più swing", "un build più lungo prima del drop") diventano piccoli cambi nella partitura.
Non è automazione della fantasia: sono gli attrezzi del mestiere.

| Punto | Cosa | Misura | Fatto |
| --- | --- | --- | --- |
| 4.1 | Teoria: scale e modi, accordi per grado, progressioni, condotta delle voci, basso dagli accordi | medio | [ ] |
| 4.2 | Ritmo: pattern scritti come testo, euclidei, swing, umanizzazione, note fantasma | piccolo | [ ] |
| 4.3 | Struttura: sezioni tipo e transizioni automatiche | medio | [ ] |
| 4.4 | Variazione controllata di riff e pattern | piccolo | [ ] |
| 4.5 | Tempo e metro: cambi di BPM, 3/4, 6/8, 7/8 | medio | [ ] |
| 4.6 | Idee in ingresso: un file MIDI suonato dall'utente diventa materiale della partitura | piccolo | [ ] |

## 4.1 Teoria

- `key = Key("Re", "minore")`; `key.chord(1)`, `key.chord(6, "7")`; `progression("i VI III VII")`.
- Voicing con la condotta delle voci (le note si muovono il meno possibile) e basso ricavato dagli accordi.
- Oggi ogni canzone ha la sua funzione `deg()` e le sue tabelle di accordi: diventano comuni in `musica/`.

## 4.2 Ritmo

- `pattern("x..x..x...x.x...")` → colpi sui sedicesimi; `euclid(5, 16)`.
- `swing(0.56)` per traccia o per canzone.
- Umanizzazione di tempo e forza con un seme fisso, così il render resta ripetibile bit per bit.
- Note fantasma.

## 4.3 Struttura e transizioni

- Sezioni tipo: intro, build, drop, break, outro, con regole su cosa entra ed esce.
- Transizioni messe da sole:
  - rullata alla fine di un build;
  - riser prima del drop (pacchetto 3);
  - calo di volume o filtro che si chiude prima del drop;
  - impatto sul drop.
- Tutto si può spegnere o regolare per sezione.

## 4.4 Variazione

- `vary(riff, quanto=0.2, seme=3)`: il riff cambia poco a ogni ripetizione, in modo ripetibile.
- Domanda e risposta tra due tracce.

## 4.5 Tempo e metro

- `s.tempo(bar, 128)` e `s.meter(bar, 3, 4)`, scritti nella mappa del tempo di Ardour (Lua: `Temporal.TempoMap`,
  già usata per il tempo iniziale).
- Nel render i tick diventano secondi seguendo la mappa.
- Da verificare: i cambi di tempo graduali (rampe) in Ardour e il loro calcolo esatto.

## 4.6 Idee in ingresso

- Un `.mid` suonato dall'utente (tastiera, app) si legge con `Song.from_midi(...)`, oppure si aggiunge a una
  traccia. È materiale da cui Claude parte per arrangiare.
- Quantizzazione facoltativa.

## Verifica del pacchetto

- `songs/prova_scrittura.py` usa tutto: `make song` OK, `make da-zero` OK.
- Le impronte delle canzoni già fatte sono invariate. I loro aiuti locali (`deg()`, `CHORDS`) restano finché non
  si decide di riscriverle.
