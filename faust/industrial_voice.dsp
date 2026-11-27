// industrial_voice — strumento LV2: la voce campionata "tu", "ki", "bam" (snd_voice nello sketch).
// Note 48 = tu, 49 = ki, 50 = bam (docs/note-map.md). Velocity = volume (velocity / 127).
// I campioni sono dentro il plugin (faust/industrial_voice_samples.lib, da tools/make_voice_lib.py).
// MIDI: CC91 = riverbero (0 normale, 127 breakdown), come il kit.
//
// 4 uscite, da collegare a industrial_fx: stereo asciutto, mandata riverbero, mandata delay (vuota).

declare name "industrial_voice";
declare author "musicaai";
declare nvoices "16";  // il plugin parte con meta' voci (8), come vuole faust2lv2

import("stdfaust.lib");
il = library("industrial.lib");

freq = hslider("freq", 440, 20, 20000, 0.01);
gain = hslider("gain", 0.5, 0, 1, 0.001);
gate = button("gate");

mode = hslider("[0] reverb mode (0 normale, 1 breakdown) [midi:ctrl 91]", 0, 0, 1, 1);
level = hslider("[1] level", 1, 0, 2, 0.01);

vs = library("industrial_voice_samples.lib");

process = il.voxvoice(vs.voxStarts, vs.voxLens, vs.voxNorm, vs.voxTable, freq, gain, gate, mode)
          : *(level), *(level), *(level), _;
