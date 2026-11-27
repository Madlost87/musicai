# Pacchetti: la strada verso il pacchetto completo

Obiettivo: un pacchetto completo di strumenti, effetti e strumenti di mix con cui Claude scrive le canzoni (la
parte di fantasia) e tutto il resto è script: render, sessione Ardour, verifica. Ardour viene prima; Ableton è
sempre dopo e non decide mai le scelte.

## Stato

| Pacchetto | Cosa porta | Stato |
| --- | --- | --- |
| Base | il giro (render = Ardour, verificato, `make da-zero`), batteria industrial, basso synth, voce, pianoforte di Ardour, volume nel tempo | fatto (27/11/2026) |
| [1. Primo pacchetto](1-primo-pacchetto.md) | strumenti General MIDI, pan, synth con carattere, effetti di qualità, strumenti campionati, brano vetrina | in corso: da 1.1 a 1.4 fatti (27/11), prossimo 1.5 strumenti campionati di qualità |
| [2. Mix e master](2-mix-e-master.md) | gruppi e mandate, catena del master, loudness, misure, export per condividere | da fare |
| [3. Strumenti completi](3-strumenti-completi.md) | batteria elettronica nostra, synth FM e pizzicati, transizioni, i tuoi campioni, tracce audio, voci | da fare |
| [4. Scrittura e arrangiamento](4-scrittura-e-arrangiamento.md) | scale e accordi, pattern e groove, struttura e transizioni, variazioni, tempo e metro, idee in MIDI | da fare |
| [5. Ableton](5-ableton.md) | lo stesso giro verso Ableton | solo dopo 1-4, se serve |

**Pacchetto completo = 1, 2, 3 e 4 fatti**: per lavorare in Ardour non manca niente. Il 5 si fa se e quando serve.

Ordine: 1 per primo (allarga subito i suoni). 2 e 4 si possono scambiare. 3 dopo l'1, perché usa le sue basi:
catene di effetti, preset, campionati.

## Quando un punto è fatto (vale per tutti)

1. C'è nella partitura (`musica/score.py`, con nomi semplici), nel render e nella sessione Ardour, con gli stessi
   valori.
2. Solo plugin LV2: il render (`build/lv2render`) suona solo quelli. Niente plugin solo VST3 o CLAP.
3. Le canzoni già fatte non cambiano. Le manopole nuove partono dal suono di oggi. Prova: il render di
   `sottopasso` e di `ferro_e_legno` resta identico bit per bit, cioè stessa impronta `sha256sum` di `mix.wav`
   e delle tracce. Il render è ripetibile bit per bit (verificato il 27/11).
4. Una canzone di prova (`songs/prova_<cosa>.py`) passa il giro completo: `make song NAME=prova_<cosa>` dice OK.
5. `make da-zero NAME=prova_<cosa>` dice OK (sorgenti puliti, casa vuota).
6. Tutto è tracciato:
   - la tabella "Cosa può contenere una canzone" del README;
   - `CLAUDE.md` e `docs/diario.md`;
   - `docs/note-map.md`, se il punto tocca il MIDI;
   - la casella spuntata qui e nella spec del pacchetto.
7. L'utente ha sentito il risultato nel render e ha detto la sua.

Ogni spec descrive ogni punto così:
- cosa ottieni;
- come si scrive nella partitura;
- come si fa;
- come si verifica;
- rischi e decisioni aperte;
- misura: piccolo, medio o grande.

Le scelte segnate "da verificare" si decidono con una prova prima di scrivere il codice, e l'esito va nel diario.
Le spec si possono cambiare: se una prova smentisce un'ipotesi, si corregge la spec e si annota il perché.
