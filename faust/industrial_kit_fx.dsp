// industrial_kit_fx — effetto LV2 da mettere subito dopo industrial_kit nello stesso canale.
// Ingressi (le 5 uscite del kit): L, R, mandata riverbero, cassa, impulsi cassa.
// Uscita: stereo con riverbero e rumble gia' dentro.
//
// Rumble come nello sketch: cassa -> riverbero lungo -> passa-basso -> saturazione -> ducking a ogni cassa.
// Il codice sta in industrial.lib (kitfx). I default di "reverb return" e "rumble drive" sono tarati
// sullo sketch con tools/ab_kit.py.

declare name "industrial_kit_fx";
declare author "musicaai";

import("stdfaust.lib");
il = library("industrial.lib");

revReturn = hslider("[0] reverb return", 1.75, 0, 4, 0.01);   // tarato con tools/ab_kit.py
revT60    = hslider("[1] reverb t60", 2.5, 0.3, 8, 0.1);
rumLevel  = hslider("[2] rumble level", 0.4, 0, 1, 0.01);
rumT60    = hslider("[3] rumble t60", 3.5, 0.5, 8, 0.1);
rumCut    = hslider("[4] rumble cutoff", 140, 40, 400, 1);
rumDrive  = hslider("[5] rumble drive", 1.18, 0.01, 30, 0.01);  // tarato con tools/ab_kit.py
duckDepth = hslider("[6] duck depth", 0.95, 0, 1, 0.01);
duckRel   = hslider("[7] duck release", 0.12, 0.02, 0.5, 0.01);
// volume d'uscita: il kit "nudo" arriva oltre 0 dBFS (lo sketch normalizza alla fine, una DAW no).
// Default tarato con tools/ardour_test.py per lasciare margine a synth e voce sul master.
outGain   = hslider("[8] output", -16, -40, 6, 0.1) : ba.db2linear;

process = il.kitfx(revReturn, revT60, rumLevel, rumT60, rumCut, rumDrive, duckDepth, duckRel) : *(outGain), *(outGain);
