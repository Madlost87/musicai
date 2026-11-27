// industrial_fx — effetto LV2 per synth e voce: riverbero + delay a ottavo puntato.
// Da mettere subito dopo industrial_synth o industrial_voice nello stesso canale.
// Ingressi: L, R, mandata riverbero, mandata delay. Uscita: stereo.
// Codice in industrial.lib (busfx). Riverbero tarato sullo sketch con tools/ab_synth_voice.py.

declare name "industrial_fx";
declare author "musicaai";

import("stdfaust.lib");
il = library("industrial.lib");

revReturn = hslider("[0] reverb return", 1.98, 0, 4, 0.01);   // tarato sul synth con tools/ab_synth_voice.py
revT60    = hslider("[1] reverb t60", 2.5, 0.3, 8, 0.1);
bpm       = hslider("[2] bpm", 130, 60, 200, 0.1);
steps     = hslider("[3] delay (sedicesimi)", 3, 1, 8, 1);       // 3 = ottavo puntato
fb        = hslider("[4] delay ripetizioni (calo)", 0.4, 0, 0.9, 0.01);
dCut      = hslider("[5] delay scurimento Hz", 1800, 200, 8000, 1);
// stesso volume d'uscita del kit: le tracce restano in equilibrio tra loro come nello sketch
outGain   = hslider("[6] output", -16, -40, 6, 0.1) : ba.db2linear;

dTime = steps * 60.0 / bpm / 4.0;

process = il.busfx(revReturn, revT60, dTime, fb, dCut) : *(outGain), *(outGain);
