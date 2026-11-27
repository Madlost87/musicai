// lv2render — suona un plugin LV2 fuori da qualunque DAW: note MIDI da file, audio in uscita su file.
// Fa il render delle canzoni con gli stessi plugin che carica Ardour (i nostri Faust, e quelli di Ardour come
// ACE Fluid Synth), e serve a verificarli senza passare da Ardour.
//
// Compilazione (lo fa il Makefile):  cc -O2 -o build/lv2render tools/lv2render.c $(pkg-config --cflags --libs lilv-0)
// Uso:
//   lv2render URI SR FRAMES OUT.f32 [--in IN.f32 [--in-ch N]] [--midi EVENTI.txt] [--preset STATO.ttl]
//             [--set simbolo=valore ...] [--auto simbolo=PUNTI.txt ...]
//     OUT.f32 / IN.f32: float32 grezzi, canali interlacciati (tanti quante le porte audio)
//     --in-ch N: IN.f32 ha N canali; gli ingressi del plugin in più (es. sidechain del compressore) hanno silenzio
//     PUNTI.txt: automazione di una manopola, una riga "campione valore" per punto, in linea retta tra i punti;
//                il valore si aggiorna all'inizio di ogni blocco, come fa Ardour (che usa blocchi da 1024)
//     EVENTI.txt: una riga per evento "campione status dato1 [dato2]" (decimali), in ordine di tempo;
//                 senza dato2 e' un messaggio di 2 byte (cambio di programma)
//     STATO.ttl: preset LV2, caricato come fa Ardour (es. il file di campioni di ACE Fluid Synth)
//   lv2render --ports URI
//     una riga per porta: indice, simbolo, tipo (audio/control/atom/cv/altro), in/out, default, min, max, nome
//
// Il render non e' in tempo reale, come l'export di Ardour: il lavoro che il plugin affida al suo "aiutante"
// (worker: per esempio caricare i campioni) viene eseguito subito, e la porta "freewheeling" (se c'e') vale 1.
// I plugin cercati da lilv: LV2_PATH (musica/instruments.py ci aggiunge quelli di Ardour).
#include <lilv/lilv.h>
#include <lv2/atom/atom.h>
#include <lv2/atom/util.h>
#include <lv2/buf-size/buf-size.h>
#include <lv2/midi/midi.h>
#include <lv2/options/options.h>
#include <lv2/parameters/parameters.h>
#include <lv2/state/state.h>
#include <lv2/urid/urid.h>
#include <lv2/worker/worker.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define BLOCK 512
#define MAXURI 1024
#define ATOM_CAP 65536
#define MAXPORTS 64

static char *uris[MAXURI];
static int nuris = 0;

static LV2_URID map_uri(LV2_URID_Map_Handle h, const char *uri) {
    (void)h;
    for (int i = 0; i < nuris; i++)
        if (!strcmp(uris[i], uri)) return i + 1;
    if (nuris == MAXURI) return 0;
    uris[nuris] = strdup(uri);
    return ++nuris;
}

static const char *unmap_uri(LV2_URID_Unmap_Handle h, LV2_URID u) {
    (void)h;
    return (u >= 1 && (int)u <= nuris) ? uris[u - 1] : NULL;
}

typedef struct { long t; unsigned char b[3]; int n; } Ev;     // n = byte del messaggio (2 o 3)

// automazione di una manopola: punti (campione, valore), in linea retta tra un punto e l'altro
typedef struct { uint32_t port; long n, cur; long *t; float *v; } Auto;

static float auto_value(Auto *a, long pos) {
    if (pos <= a->t[0]) return a->v[0];
    if (pos >= a->t[a->n - 1]) return a->v[a->n - 1];
    while (a->cur + 1 < a->n && a->t[a->cur + 1] <= pos) a->cur++;   // le posizioni crescono: si va avanti
    long t0 = a->t[a->cur], t1 = a->t[a->cur + 1];
    float v0 = a->v[a->cur], v1 = a->v[a->cur + 1];
    return t1 == t0 ? v1 : v0 + (v1 - v0) * (float)(pos - t0) / (float)(t1 - t0);
}

// ---------------------------------------------------------------- worker, eseguito subito (render offline)
static const LV2_Worker_Interface *worker = NULL;
static LV2_Handle handle = NULL;
typedef struct { uint32_t size; void *data; } Resp;
static Resp *resps = NULL;
static int nresps = 0, capresps = 0;

static LV2_Worker_Status respond(LV2_Worker_Respond_Handle h, uint32_t size, const void *data) {
    (void)h;
    if (nresps == capresps) { capresps = capresps ? 2 * capresps : 16; resps = realloc(resps, capresps * sizeof(Resp)); }
    resps[nresps].size = size;
    resps[nresps].data = malloc(size ? size : 1);
    memcpy(resps[nresps].data, data, size);
    nresps++;
    return LV2_WORKER_SUCCESS;
}

static LV2_Worker_Status schedule_work(LV2_Worker_Schedule_Handle h, uint32_t size, const void *data) {
    (void)h;
    if (!worker || !worker->work) return LV2_WORKER_ERR_UNKNOWN;
    return worker->work(handle, respond, NULL, size, data);
}

static void deliver_responses(void) {      // dopo ogni run, come un host vero
    for (int i = 0; i < nresps; i++) {
        if (worker && worker->work_response) worker->work_response(handle, resps[i].size, resps[i].data);
        free(resps[i].data);
    }
    nresps = 0;
    if (worker && worker->end_run) worker->end_run(handle);
}

// ---------------------------------------------------------------- valori delle porte da un preset
static const LilvPlugin *gplug;
static LilvWorld *gworld;
static float *gctrl;
static LV2_URID ty_float, ty_double, ty_int, ty_long, ty_bool;

static void set_port_value(const char *sym, void *user, const void *value, uint32_t size, uint32_t type) {
    (void)user;
    LilvNode *s = lilv_new_string(gworld, sym);
    const LilvPort *port = lilv_plugin_get_port_by_symbol(gplug, s);
    lilv_node_free(s);
    if (!port) return;
    float v;
    if (type == ty_float && size == sizeof(float)) v = *(const float *)value;
    else if (type == ty_double && size == sizeof(double)) v = (float)*(const double *)value;
    else if ((type == ty_int || type == ty_bool) && size == sizeof(int32_t)) v = (float)*(const int32_t *)value;
    else if (type == ty_long && size == sizeof(int64_t)) v = (float)*(const int64_t *)value;
    else return;
    gctrl[lilv_port_get_index(gplug, port)] = v;
}

static int print_ports(LilvWorld *world, const LilvPlugin *plug) {
    LilvNode *c_audio = lilv_new_uri(world, LILV_URI_AUDIO_PORT), *c_control = lilv_new_uri(world, LILV_URI_CONTROL_PORT);
    LilvNode *c_input = lilv_new_uri(world, LILV_URI_INPUT_PORT), *c_atom = lilv_new_uri(world, LV2_ATOM__AtomPort);
    LilvNode *c_cv = lilv_new_uri(world, LILV_URI_CV_PORT);
    uint32_t nports = lilv_plugin_get_num_ports(plug);
    float *mins = calloc(nports, sizeof(float)), *maxs = calloc(nports, sizeof(float)), *defs = calloc(nports, sizeof(float));
    lilv_plugin_get_port_ranges_float(plug, mins, maxs, defs);
    for (uint32_t p = 0; p < nports; p++) {
        const LilvPort *port = lilv_plugin_get_port_by_index(plug, p);
        const char *kind = lilv_port_is_a(plug, port, c_audio) ? "audio" : lilv_port_is_a(plug, port, c_control) ? "control"
                         : lilv_port_is_a(plug, port, c_atom) ? "atom" : lilv_port_is_a(plug, port, c_cv) ? "cv" : "altro";
        LilvNode *name = lilv_port_get_name(plug, port);
        printf("%u\t%s\t%s\t%s\t%.9g\t%.9g\t%.9g\t%s\n", p, lilv_node_as_string(lilv_port_get_symbol(plug, port)), kind,
               lilv_port_is_a(plug, port, c_input) ? "in" : "out", defs[p], mins[p], maxs[p],
               name ? lilv_node_as_string(name) : "");
        lilv_node_free(name);
    }
    return 0;
}

int main(int argc, char **argv) {
    if (argc == 3 && !strcmp(argv[1], "--ports")) {
        LilvWorld *world = lilv_world_new();
        lilv_world_load_all(world);
        LilvNode *u = lilv_new_uri(world, argv[2]);
        const LilvPlugin *plug = lilv_plugins_get_by_uri(lilv_world_get_all_plugins(world), u);
        if (!plug) { fprintf(stderr, "plugin non trovato: %s\n", argv[2]); return 1; }
        return print_ports(world, plug);
    }
    if (argc < 5) {
        fprintf(stderr, "uso: %s URI SR FRAMES OUT.f32 [--in IN.f32] [--midi EV.txt] [--preset STATO.ttl] [--set sym=val ...]\n"
                        "     %s --ports URI\n", argv[0], argv[0]);
        return 1;
    }
    const char *uri = argv[1];
    double sr = atof(argv[2]);
    long frames = atol(argv[3]);
    const char *outpath = argv[4], *inpath = NULL, *midipath = NULL, *presetpath = NULL;
    const char *sets[64], *autoargs[64];
    int nsets = 0, nautoargs = 0, in_ch = -1;
    for (int i = 5; i < argc; i++) {
        if (!strcmp(argv[i], "--in") && i + 1 < argc) inpath = argv[++i];
        else if (!strcmp(argv[i], "--in-ch") && i + 1 < argc) in_ch = atoi(argv[++i]);
        else if (!strcmp(argv[i], "--auto") && i + 1 < argc && nautoargs < 64) autoargs[nautoargs++] = argv[++i];
        else if (!strcmp(argv[i], "--midi") && i + 1 < argc) midipath = argv[++i];
        else if (!strcmp(argv[i], "--preset") && i + 1 < argc) presetpath = argv[++i];
        else if (!strcmp(argv[i], "--set") && i + 1 < argc && nsets < 64) sets[nsets++] = argv[++i];
        else { fprintf(stderr, "argomento sconosciuto: %s\n", argv[i]); return 1; }
    }

    LilvWorld *world = lilv_world_new();
    lilv_world_load_all(world);
    LilvNode *uri_node = lilv_new_uri(world, uri);
    const LilvPlugin *plug = lilv_plugins_get_by_uri(lilv_world_get_all_plugins(world), uri_node);
    if (!plug) { fprintf(stderr, "plugin non trovato: %s\n", uri); return 1; }

    // funzioni che i plugin possono chiedere all'host
    LV2_URID_Map map = {NULL, map_uri};
    LV2_URID_Unmap unmap = {NULL, unmap_uri};
    LV2_Worker_Schedule sched = {NULL, schedule_work};
    int32_t minblock = 1, maxblock = BLOCK;
    float srate = (float)sr;
    LV2_URID a_int = map_uri(NULL, LV2_ATOM__Int);
    LV2_Options_Option options[] = {
        {LV2_OPTIONS_INSTANCE, 0, map_uri(NULL, LV2_BUF_SIZE__minBlockLength), sizeof(int32_t), a_int, &minblock},
        {LV2_OPTIONS_INSTANCE, 0, map_uri(NULL, LV2_BUF_SIZE__maxBlockLength), sizeof(int32_t), a_int, &maxblock},
        {LV2_OPTIONS_INSTANCE, 0, map_uri(NULL, LV2_PARAMETERS__sampleRate), sizeof(float),
         map_uri(NULL, LV2_ATOM__Float), &srate},
        {LV2_OPTIONS_INSTANCE, 0, 0, 0, 0, NULL}};
    LV2_Feature f_map = {LV2_URID__map, &map}, f_unmap = {LV2_URID__unmap, &unmap};
    LV2_Feature f_bounded = {LV2_BUF_SIZE__boundedBlockLength, NULL}, f_opts = {LV2_OPTIONS__options, options};
    LV2_Feature f_sched = {LV2_WORKER__schedule, &sched};
    const LV2_Feature *features[] = {&f_map, &f_unmap, &f_bounded, &f_opts, &f_sched, NULL};
    LV2_URID midi_ev = map_uri(NULL, LV2_MIDI__MidiEvent);
    LV2_URID atom_seq = map_uri(NULL, LV2_ATOM__Sequence);
    LV2_URID atom_chunk = map_uri(NULL, LV2_ATOM__Chunk);
    ty_float = map_uri(NULL, LV2_ATOM__Float);
    ty_double = map_uri(NULL, LV2_ATOM__Double);
    ty_int = a_int;
    ty_long = map_uri(NULL, LV2_ATOM__Long);
    ty_bool = map_uri(NULL, LV2_ATOM__Bool);

    LilvInstance *inst = lilv_plugin_instantiate(plug, sr, features);
    if (!inst) { fprintf(stderr, "istanza non creata (manca qualcosa che il plugin richiede?)\n"); return 1; }
    handle = lilv_instance_get_handle(inst);
    worker = (const LV2_Worker_Interface *)lilv_instance_get_extension_data(inst, LV2_WORKER__interface);

    LilvNode *c_audio = lilv_new_uri(world, LILV_URI_AUDIO_PORT);
    LilvNode *c_control = lilv_new_uri(world, LILV_URI_CONTROL_PORT);
    LilvNode *c_input = lilv_new_uri(world, LILV_URI_INPUT_PORT);
    LilvNode *c_atom = lilv_new_uri(world, LV2_ATOM__AtomPort);
    LilvNode *c_freewheel = lilv_new_uri(world, LV2_CORE__freeWheeling);

    uint32_t nports = lilv_plugin_get_num_ports(plug);
    float *mins = calloc(nports, sizeof(float)), *maxs = calloc(nports, sizeof(float)), *defs = calloc(nports, sizeof(float));
    lilv_plugin_get_port_ranges_float(plug, mins, maxs, defs);
    float *ctrl = calloc(nports, sizeof(float));
    float *ains[MAXPORTS], *aouts[MAXPORTS];
    uint8_t *atom_outs[MAXPORTS], *atom_extra_ins[MAXPORTS];
    int nin = 0, nout = 0, natom_out = 0, natom_extra = 0, atom_port = -1;
    float *dummy = calloc(BLOCK, sizeof(float));
    uint8_t *seqbuf = aligned_alloc(8, ATOM_CAP);   // note MIDI, una sequenza per blocco
    for (uint32_t p = 0; p < nports; p++) {
        const LilvPort *port = lilv_plugin_get_port_by_index(plug, p);
        int is_in = lilv_port_is_a(plug, port, c_input);
        if (lilv_port_is_a(plug, port, c_audio)) {
            float *buf = calloc(BLOCK, sizeof(float));
            if (is_in && nin < MAXPORTS) ains[nin++] = buf;
            else if (!is_in && nout < MAXPORTS) aouts[nout++] = buf;
            lilv_instance_connect_port(inst, p, buf);
        } else if (lilv_port_is_a(plug, port, c_control)) {
            ctrl[p] = isnan(defs[p]) ? 0.0f : defs[p];
            lilv_instance_connect_port(inst, p, &ctrl[p]);
        } else if (lilv_port_is_a(plug, port, c_atom)) {
            uint8_t *buf = aligned_alloc(8, ATOM_CAP);
            memset(buf, 0, ATOM_CAP);
            if (is_in && atom_port < 0) { atom_port = p; free(buf); buf = seqbuf; }
            else if (is_in && natom_extra < MAXPORTS) atom_extra_ins[natom_extra++] = buf;
            else if (natom_out < MAXPORTS) atom_outs[natom_out++] = buf;
            lilv_instance_connect_port(inst, p, buf);
        } else {
            lilv_instance_connect_port(inst, p, dummy);    // cv e altro: mai a NULL
        }
    }
    // fuori tempo reale, come l'export di Ardour
    const LilvPort *fw = lilv_plugin_get_port_by_designation(plug, c_input, c_freewheel);
    if (fw) ctrl[lilv_port_get_index(plug, fw)] = 1.0f;

    if (presetpath) {
        LilvState *st = lilv_state_new_from_file(world, &map, NULL, presetpath);
        if (!st) { fprintf(stderr, "preset non leggibile: %s\n", presetpath); return 1; }
        gplug = plug; gworld = world; gctrl = ctrl;
        lilv_state_restore(st, inst, set_port_value, NULL, 0, features);
        lilv_state_free(st);
        deliver_responses();
    }
    for (int s = 0; s < nsets; s++) {
        const char *eq = strchr(sets[s], '=');
        int found = 0;
        for (uint32_t p = 0; eq && p < nports; p++) {
            const LilvPort *port = lilv_plugin_get_port_by_index(plug, p);
            const char *sym = lilv_node_as_string(lilv_port_get_symbol(plug, port));
            if (strlen(sym) == (size_t)(eq - sets[s]) && !strncmp(sets[s], sym, eq - sets[s])) {
                ctrl[p] = atof(eq + 1);
                found = 1;
            }
        }
        if (!found) { fprintf(stderr, "parametro sconosciuto: %s\n", sets[s]); return 1; }
    }
    Auto autos[64];
    int nautos = 0;
    for (int s = 0; s < nautoargs; s++) {
        const char *eq = strchr(autoargs[s], '=');
        int port = -1;
        for (uint32_t p = 0; eq && p < nports; p++) {
            const char *sym = lilv_node_as_string(lilv_port_get_symbol(plug, lilv_plugin_get_port_by_index(plug, p)));
            if (strlen(sym) == (size_t)(eq - autoargs[s]) && !strncmp(autoargs[s], sym, eq - autoargs[s])) port = p;
        }
        if (port < 0) { fprintf(stderr, "automazione di un parametro sconosciuto: %s\n", autoargs[s]); return 1; }
        FILE *f = fopen(eq + 1, "r");
        if (!f) { perror(eq + 1); return 1; }
        Auto *a = &autos[nautos++];
        a->port = port; a->n = 0; a->cur = 0; a->t = NULL; a->v = NULL;
        long t, capa = 0; float v;
        while (fscanf(f, "%ld %f", &t, &v) == 2) {
            if (a->n == capa) { capa = capa ? 2 * capa : 256; a->t = realloc(a->t, capa * sizeof(long)); a->v = realloc(a->v, capa * sizeof(float)); }
            a->t[a->n] = t; a->v[a->n] = v; a->n++;
        }
        fclose(f);
        if (a->n == 0) { fprintf(stderr, "automazione senza punti: %s\n", eq + 1); return 1; }
    }

    Ev *evs = NULL;
    long nev = 0, cap = 0;
    if (midipath) {
        FILE *f = fopen(midipath, "r");
        if (!f) { perror(midipath); return 1; }
        char line[256];
        while (fgets(line, sizeof line, f)) {          // "campione status dato1 [dato2]": 2 o 3 byte
            long t; int a, b, c = 0;
            int k = sscanf(line, "%ld %d %d %d", &t, &a, &b, &c);
            if (k < 3) continue;
            if (nev == cap) { cap = cap ? 2 * cap : 4096; evs = realloc(evs, cap * sizeof(Ev)); }
            evs[nev].t = t; evs[nev].b[0] = a; evs[nev].b[1] = b; evs[nev].b[2] = c; evs[nev].n = k == 4 ? 3 : 2;
            nev++;
        }
        fclose(f);
    }

    FILE *fin = inpath ? fopen(inpath, "rb") : NULL;
    if (inpath && !fin) { perror(inpath); return 1; }
    FILE *fout = fopen(outpath, "wb");
    if (!fout) { perror(outpath); return 1; }
    int fch = in_ch >= 0 ? in_ch : nin;                    // canali nel file d'ingresso
    float *inter_in = calloc(BLOCK * (fch ? fch : 1), sizeof(float));
    float *inter_out = calloc(BLOCK * (nout ? nout : 1), sizeof(float));

    lilv_instance_activate(inst);
    long e = 0;
    for (long pos = 0; pos < frames; pos += BLOCK) {
        uint32_t n = (frames - pos) < BLOCK ? (uint32_t)(frames - pos) : BLOCK;
        if (fin) {
            size_t got = fread(inter_in, sizeof(float) * fch, n, fin);
            for (size_t j = got; j < n; j++) for (int c = 0; c < fch; c++) inter_in[j * fch + c] = 0.0f;
            for (int c = 0; c < nin; c++)
                for (uint32_t j = 0; j < n; j++) ains[c][j] = c < fch ? inter_in[j * fch + c] : 0.0f;
        }
        for (int a = 0; a < nautos; a++) ctrl[autos[a].port] = auto_value(&autos[a], pos);
        if (atom_port >= 0) {
            LV2_Atom_Sequence *seq = (LV2_Atom_Sequence *)seqbuf;
            seq->atom.type = atom_seq;
            seq->atom.size = sizeof(LV2_Atom_Sequence_Body);
            seq->body.unit = 0;
            seq->body.pad = 0;
            while (e < nev && evs[e].t < pos + n) {
                uint8_t *end = (uint8_t *)LV2_ATOM_BODY(&seq->atom) + seq->atom.size;
                LV2_Atom_Event *ev = (LV2_Atom_Event *)end;
                ev->time.frames = evs[e].t < pos ? 0 : evs[e].t - pos;
                ev->body.type = midi_ev;
                ev->body.size = evs[e].n;
                memcpy(ev + 1, evs[e].b, evs[e].n);
                seq->atom.size += lv2_atom_pad_size(sizeof(LV2_Atom_Event) + evs[e].n);
                e++;
            }
        }
        for (int a = 0; a < natom_extra; a++) {                   // altri ingressi atom: sequenze vuote
            LV2_Atom_Sequence *seq = (LV2_Atom_Sequence *)atom_extra_ins[a];
            seq->atom.type = atom_seq;
            seq->atom.size = sizeof(LV2_Atom_Sequence_Body);
            seq->body.unit = 0;
            seq->body.pad = 0;
        }
        for (int a = 0; a < natom_out; a++) {                      // uscite atom: spazio disponibile
            LV2_Atom *at = (LV2_Atom *)atom_outs[a];
            at->type = atom_chunk;
            at->size = ATOM_CAP - sizeof(LV2_Atom);
        }
        lilv_instance_run(inst, n);
        deliver_responses();
        for (int c = 0; c < nout; c++) for (uint32_t j = 0; j < n; j++) inter_out[j * nout + c] = aouts[c][j];
        fwrite(inter_out, sizeof(float) * nout, n, fout);
    }
    lilv_instance_deactivate(inst);
    lilv_instance_free(inst);
    fclose(fout);
    if (fin) fclose(fin);
    fprintf(stderr, "%s: %ld campioni, %d ingressi audio, %d uscite audio, %ld eventi MIDI%s\n", uri, frames, nin, nout,
            nev, presetpath ? ", preset caricato" : "");
    return 0;
}
