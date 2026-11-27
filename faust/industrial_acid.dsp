// industrial_acid — strumento LV2: il basso acido alla 303 (pacchetto 1.3), monofonico.
// Stessa voce di industrial_synth2 (synthvoice2) con i valori del 303: dente di sega, filtro a 24 dB molto
// risonante con un inviluppo ampio, accento sulle note forti, scivolata.
// Monofonico: una voce sola. Una nota che parte prima che la precedente finisca (note legate, Track.slide nella
// partitura) non riparte: l'architettura LV2 ruba la voce senza spegnere il gate, e l'altezza ci scivola sopra.
// MIDI: CC74 cutoff, CC7 volume, CC71 risonanza, CC73 attacco, CC72 rilascio; pitch bend.
// 4 uscite come industrial_synth: stereo, mandata riverbero, mandata delay (-> industrial_fx).

declare name "industrial_acid";
declare author "musicaai";
declare nvoices "2";  // faust2lv2 ne attiva la meta': una voce sola

il = library("industrial.lib");

//               forma stonat unis largh sub  ris  pend  inv.filt dec.filt attacco decad sost  rilascio
process = il.synth2ui(0.0, 0.0, 0.0, 0.0, 0.0, 0.8, 1.0, 3.5, 0.18, 0.002, 0.25, 0.25, 0.02,
//               sabbia spinta tono scivolata accento riverbero delay
                 0.0, 3.0, 7000, 0.06, 1.0, 0.06, 0.2);
