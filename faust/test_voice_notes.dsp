// test_voice_notes — suona tu, ki, bam (note 48, 49, 50), una al secondo, con note corte (0.1 s):
// il campione deve suonare comunque fino in fondo. Serve a tools/ab_synth_voice.py.
import("stdfaust.lib");
il = library("industrial.lib");

t = ba.time / ma.SR;
slot = min(2, int(t));
gate = (t - slot) < 0.1;
vs = library("industrial_voice_samples.lib");
process = il.voxvoice(vs.voxStarts, vs.voxLens, vs.voxNorm, vs.voxTable, ba.midikey2hz(48 + slot), 1.0, gate, 0);
