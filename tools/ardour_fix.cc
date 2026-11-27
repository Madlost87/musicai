// ardour_fix — corregge un crash di Ardour 9.8 all'apertura di una sessione (caricato con LD_PRELOAD dal Makefile).
//
// Il difetto: la risoluzione dell'orologio interno di Ardour (Temporal::_superclock_ticks_per_second) parte da 0
// e viene impostata solo da Temporal::reset(), durante il caricamento della sessione. Temporal::init() all'avvio
// non la imposta. Se in quell'intervallo l'editor riceve un movimento del mouse sulla timeline, calcola la
// posizione del cursore agganciato alla griglia dividendo per quella risoluzione: divisione per zero, crash
// (SIGFPE, "Eccezione in virgola mobile"). Succede tipicamente subito dopo "Start" nella finestra dell'audio.
//
// La correzione: all'avvio del processo la imposta al valore che Temporal::reset() usa per ogni sessione
// (282240000). Quando la sessione carica, Ardour la reimposta da se' (dal file della sessione) come sempre.
//
// Compilazione (lo fa il Makefile):
//   g++ -O2 -shared -fPIC -o build/ardour_fix.so tools/ardour_fix.cc -L/usr/lib/ardour9 -ltemporal
//       -Wl,-rpath,/usr/lib/ardour9
#include <cstdint>
#include <cstdio>
#include <cstdlib>

namespace Temporal {
extern int64_t _superclock_ticks_per_second;           // libtemporal (superclock_t)
void set_superclock_ticks_per_second (int64_t);
}

static const int64_t DEFAULT_RATE = 282240000;         // 2^10 * 3^2 * 5^4 * 7^2, come Temporal::reset()

__attribute__((constructor)) static void musicaai_ardour_fix ()
{
	if (Temporal::_superclock_ticks_per_second == 0) {
		Temporal::set_superclock_ticks_per_second (DEFAULT_RATE);
		if (std::getenv ("MUSICAAI_ARDOUR_FIX_VERBOSE")) {
			std::fprintf (stderr, "musicaai: orologio interno di Ardour impostato a %lld\n",
			              (long long) Temporal::_superclock_ticks_per_second);
		}
	}
}
