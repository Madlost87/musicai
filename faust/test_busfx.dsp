// test_busfx — riverbero e delay di industrial_fx misurati separatamente (ritorno riverbero 1, uscita 0 dB).
// Ingressi: L, R, mandata riverbero, mandata delay. Uscite: 1-2 solo riverbero, 3-4 solo delay.
// Serve a tools/ab_synth_voice.py.
import("stdfaust.lib");
il = library("industrial.lib");

dT = 3.0 * 60.0 / 130.0 / 4.0;
process(l, r, rs, ds) = il.busfx(1, 2.5, dT, 0.4, 1800, 0, 0, rs, 0), il.busfx(0, 2.5, dT, 0.4, 1800, 0, 0, 0, ds);
