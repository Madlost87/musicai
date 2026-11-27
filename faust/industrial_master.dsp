// industrial_master — effetto LV2 per il bus master: la "tinta" finale dello sketch.
// Passa-alto 25 Hz -> guadagno -> saturazione tanh(1.2 x) -> volume -> tetto a -1 dBFS.
// Nello sketch il guadagno viene calcolato sul pezzo intero; qui i default sono tarati con
// tools/ab_synth_voice.py (ultima sezione) per synth + voce + kit ai volumi d'uscita di default (-16 dB).

declare name "industrial_master";
declare author "musicaai";

import("stdfaust.lib");
il = library("industrial.lib");

inGain  = hslider("[0] input gain dB", 12.9, -12, 36, 0.1) : ba.db2linear;   // tarato
drive   = hslider("[1] drive", 1.2, 0.1, 5, 0.01);
outGain = hslider("[2] output dB", -0.6, -24, 6, 0.1) : ba.db2linear;          // tarato
ceiling = hslider("[3] ceiling dBFS", -1, -12, 0, 0.1) : ba.db2linear;

process = il.master(inGain, drive, outGain, ceiling);
