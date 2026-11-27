// industrial_synth2 — strumento LV2: il synth con le manopole (pacchetto 1.3), polifonico.
// I valori di partenza ricalcano il basso sabbioso di industrial_synth (preset "basso"); i preset pad, lead e
// pluck stanno in musica/instruments.py e impostano le manopole per nome. industrial_synth resta com'e' per le
// canzoni gia' fatte.
// MIDI: CC74 cutoff, CC7 volume, CC71 risonanza, CC73 attacco, CC72 rilascio; pitch bend.
//
// 4 uscite, come industrial_synth, da collegare a industrial_fx:
//   1-2  stereo asciutto
//   3    mandata al riverbero
//   4    mandata al delay

declare name "industrial_synth2";
declare author "musicaai";
declare nvoices "32";  // faust2lv2 ne attiva la meta' (16): abbastanza per i pad

il = library("industrial.lib");

//               forma stonat unis largh sub  ris  pend  inv.filt dec.filt attacco decad sost  rilascio
process = il.synth2ui(0.0, 0.4, 0.0, 0.0, 0.3, 0.0, 0.0, 1.0, 0.05, 0.003, 0.08, 0.65, 0.06,
//               sabbia spinta tono scivolata accento riverbero delay
                 0.4, 2.2, 2500, 0.0, 0.0, 0.08, 0.25);
