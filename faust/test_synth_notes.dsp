// test_synth_notes — suona alcune note del synth a cutoff diversi, una al secondo, con la voce del plugin.
// Non e' un plugin: serve a tools/ab_synth_voice.py. La scaletta deve combaciare con SYNTH_SLOTS in quel file.
import("stdfaust.lib");
il = library("industrial.lib");

notes = (55, 55, 55, 58, 51, 60);
cuts  = (200, 800, 2250, 1000, 400, 3000);
lens  = (0.0981, 0.0981, 0.0981, 0.2942, 0.2942, 0.0981);   // 1 o 3 sedicesimi * 0.85 a 130 BPM
n = ba.count(notes);
pick(i, l) = sum(j, n, (i == j) * ba.take(j + 1, l));

t = ba.time / ma.SR;
slot = min(n - 1, int(t));
gate = (t - slot) < pick(slot, lens);
process = il.synthvoice(ba.midikey2hz(pick(slot, notes)), 1.0, gate, pick(slot, cuts), 1.0);
