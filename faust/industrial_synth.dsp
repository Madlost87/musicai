// industrial_synth — strumento LV2: il basso sabbioso del pezzo industrial (snd_synth nello sketch).
// Suona midi/industrial_synth.mid. Velocity = volume della nota (velocity / 127).
// MIDI: CC74 = cutoff (0 = 100 Hz, 127 = 8 kHz, scala logaritmica), CC7 = volume della traccia.
//
// 4 uscite, da collegare a industrial_fx subito dopo nello stesso canale:
//   1-2  stereo asciutto
//   3    mandata al riverbero
//   4    mandata al delay (ottavo puntato)

declare name "industrial_synth";
declare author "musicaai";
declare nvoices "16";  // il plugin parte con meta' voci (8), come vuole faust2lv2

import("stdfaust.lib");
il = library("industrial.lib");

freq = hslider("freq", 440, 20, 20000, 0.01);
gain = hslider("gain", 0.5, 0, 1, 0.001);
gate = button("gate");

// 0..128 perche' Faust traduce il CC come valore/128 sull'intervallo: cosi' il CC arriva tale e quale
cutoffCC = hslider("[0] cutoff (CC74: 0 = 100 Hz, 127 = 8 kHz) [midi:ctrl 74]", 64, 0, 128, 1);
cutoff = 100.0 * pow(80.0, min(cutoffCC, 127) / 127.0) : si.smoo;
volume = hslider("[1] volume [midi:ctrl 7]", 1, 0, 1, 0.001);

process = il.synthvoice(freq, gain, gate, cutoff, volume);
