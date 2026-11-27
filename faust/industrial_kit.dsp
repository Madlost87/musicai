// industrial_kit — strumento LV2: i colpi del pezzo industrial, suonati dal MIDI di `make midi`.
// Mappa note: docs/note-map.md. Velocity = volume lineare (velocity / 127).
// I suoni e la logica della voce stanno in industrial.lib (kitvoice).
//
// 5 uscite, da collegare a industrial_kit_fx subito dopo nello stesso canale:
//   1-2  stereo asciutto
//   3    mandata al riverbero
//   4    cassa (alimenta il rumble)
//   5    impulsi della cassa (comandano il ducking del rumble)

declare name "industrial_kit";
declare author "musicaai";
declare nvoices "64";   // il plugin parte con meta' voci (32): le code dei colpi non vengono tagliate quando una voce viene riusata

import("stdfaust.lib");
il = library("industrial.lib");

// controlli di voce (li imposta l'host a ogni nota)
freq = hslider("freq", 440, 20, 20000, 0.01);
gain = hslider("gain", 0.5, 0, 1, 0.001);
gate = button("gate");

// controlli del plugin
bpm = hslider("[0] bpm", 130, 60, 200, 0.1);
mode = hslider("[1] reverb mode (0 normale, 1 breakdown) [midi:ctrl 91]", 0, 0, 1, 1);
level = hslider("[2] level", 1, 0, 2, 0.01);

process = il.kitvoice(freq, gain, gate, bpm, mode) : *(level), *(level), *(level), *(level), _;
