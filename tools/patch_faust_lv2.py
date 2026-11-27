#!/usr/bin/env python3
"""Copia l'architettura LV2 di Faust in build/faust-arch/ correggendo un errore di memoria.

L'errore (Faust 2.88, /usr/share/faust/lv2.cpp): negli strumenti polifonici il buffer di ingresso
fittizio `inbuf` viene allocato per n ingressi (0 per uno strumento) ma riempito per m USCITE:

    inbuf = (float**)calloc(n, sizeof(float*));
    for (int i = 0; i < m; i++) { inbuf[i] = ...

Con 1-2 uscite il danno passa inosservato; con le 5 uscite del kit e le 4 di synth e voce
scrive fuori dalla memoria e Ardour crolla a caso ("double free", "corrupted size"), di solito
in chiusura o quando si aggiunge un altro processore. La pulizia usa gia' n: la correzione e' i < n.

Seconda correzione: lv2.cpp legge tutte le note di un blocco audio e poi suona il blocco intero, quindi
ogni nota parte all'inizio del blocco (fino a ~21 ms di ritardo con blocchi da 1024 a 48 kHz: groove
impreciso). Qui run() suona fino al campione esatto di ogni evento MIDI, applica l'evento e riprende.

Il Makefile compila i plugin con FAUSTLIB=build/faust-arch, cosi' faust2lv2 usa questa copia.
Uso:  python3 tools/patch_faust_lv2.py
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "build" / "faust-arch"
CANDIDATES = [Path("/usr/share/faust"), Path("/usr/local/share/faust"), Path("/opt/local/share/faust")]

BUG = """      inbuf = (float**)calloc(n, sizeof(float*));
      assert(n == 0 || inbuf);
      for (int i = 0; i < m; i++) {"""
FIX = """      inbuf = (float**)calloc(n, sizeof(float*));
      assert(n == 0 || inbuf);
      for (int i = 0; i < n; i++) {   // musicaai: era i < m (scrittura oltre il buffer)"""


RUN_START = "  // Process incoming MIDI events.\n  if (plugin->event_port) {"
RUN_END = "  // Process audio.\n  plugin->process_audio(n_samples, plugin->inputs, plugin->outputs);\n}"
RUN_NEW = """  // musicaai: note a tempo di campione. Si suona fino al campione di ogni evento MIDI, poi lo si applica.
  uint32_t done = 0;
  int nin = plugin->dsp[0]->getNumInputs(), nout = plugin->dsp[0]->getNumOutputs();
  float *ins[64], *outs[64];
  auto audio_upto = [&](uint32_t f) {
    if (f <= done) return;
    for (int i = 0; i < nin && i < 64; i++) ins[i] = plugin->inputs[i] + done;
    for (int i = 0; i < nout && i < 64; i++) outs[i] = plugin->outputs[i] + done;
    plugin->process_audio(f - done, ins, outs);
    done = f;
  };
  if (plugin->event_port) {
    LV2_ATOM_SEQUENCE_FOREACH(plugin->event_port, ev) {
      if (ev->body.type == plugin->midi_event) {
        uint8_t *data = (uint8_t*)(ev+1);
        int64_t f = ev->time.frames;
        audio_upto(f < 0 ? 0 : (f > (int64_t)n_samples ? n_samples : (uint32_t)f));
        if (data[0] == 0xf0)
          plugin->process_sysex(data, ev->body.size);
        else
          plugin->process_midi(data, ev->body.size);
      }
    }
  }
  audio_upto(n_samples);
}"""


def main():
    src = next((d for d in CANDIDATES if (d / "lv2.cpp").exists() and (d / "lv2ui.cpp").exists()), None)
    if src is None:
        sys.exit("non trovo lv2.cpp di Faust (installa faust)")
    OUT.mkdir(parents=True, exist_ok=True)
    code = (src / "lv2.cpp").read_text()
    if BUG in code:
        code = code.replace(BUG, FIX)
        print(f"lv2.cpp da {src}: corretto l'errore di memoria di inbuf")
    elif "for (int i = 0; i < n; i++) {\n\tinbuf[i]" in code or FIX in code:
        print(f"lv2.cpp da {src}: gia' corretto, copiato cosi' com'e'")
    else:
        sys.exit("lv2.cpp di Faust e' cambiato: controlla a mano l'allocazione di inbuf (vedi questo script)")
    if "musicaai: note a tempo di campione" not in code:
        a, b = code.find(RUN_START), code.find(RUN_END)
        if a < 0 or b < a:
            sys.exit("lv2.cpp di Faust e' cambiato: non trovo il ciclo MIDI di run() (vedi questo script)")
        code = code[:a] + RUN_NEW + code[b + len(RUN_END):]
        print("lv2.cpp: note MIDI a tempo di campione invece che a inizio blocco")
    (OUT / "lv2.cpp").write_text(code)
    shutil.copy(src / "lv2ui.cpp", OUT / "lv2ui.cpp")


if __name__ == "__main__":
    main()
