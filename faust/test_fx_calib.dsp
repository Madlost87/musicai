// test_fx_calib — misura riverbero e rumble del kit in zona lineare, per tarare i default dell'fx.
// Uscite: 1-2 = solo riverbero (ritorno 1), 3 = rumble prima della saturazione / 100 (drive minimo, niente ducking).
// Il /100 evita che il file a 16 bit di faust2sndfile tagli il segnale sopra 1.
// Usato da tools/ab_kit.py.
import("stdfaust.lib");
il = library("industrial.lib");

d = 0.0001;   // drive minimo: tanh(d*x)/d ~ x
process(l, r, s, kb, kt) = (il.kitfx(1, 2.5, 0, 3.5, 140, d, 0, 0.12, 0, 0, s, 0, 0)),
                           (il.kitfx(0, 2.5, 0.01 / d, 3.5, 140, d, 0, 0.12, 0, 0, 0, kb, kt) : (_, !));
