// test_kit_oneshots — suona ogni colpo del kit una volta, in sequenza, con la stessa voce del plugin.
// Non e' un plugin (il Makefile compila solo industrial_*.dsp): serve al confronto A/B con lo sketch.
// Usato da tools/ab_kit.py. La scaletta deve combaciare con SLOTS in quel file.

import("stdfaust.lib");
il = library("industrial.lib");

// (nota, inizio in s, durata della nota in s)
notes  = (36, 37, 38, 39, 40, 41, 42, 43, 46, 51, 47, 45);
starts = (0.0, 1.5, 3.0, 4.5, 6.0, 7.5, 10.0, 11.5, 13.0, 14.5, 16.5, 19.0);
lens   = (0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 0.1, 1.846, 3.692);
n = ba.count(notes);

t = ba.time / ma.SR;
active(i) = (t >= ba.take(i + 1, starts)) & (t < ba.take(i + 1, starts) + ba.take(i + 1, lens));
started(i) = t >= ba.take(i + 1, starts);
// nota corrente = quella dell'ultimo colpo partito
note = sum(i, n, started(i) * (ba.take(i + 1, notes) - select2(i > 0, 0, ba.take(max(1, i), notes))));
gate = sum(i, n, active(i));
freq = ba.midikey2hz(note);

process = il.kitvoice(freq, 1.0, gate, 130.0, 0);
