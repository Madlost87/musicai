# Giro di lavoro: canzone in Python -> ascolto -> MIDI + plugin Faust -> Ardour
# `make` da solo mostra l'elenco dei comandi.

SKETCH  ?= industrial
NAME    ?=
LV2_DIR ?= $(HOME)/.lv2
DSP     := $(wildcard faust/industrial_*.dsp)
PLUGINS := $(DSP:faust/%.dsp=%)
ARCH    := build/faust-arch/lv2.cpp
LIBS    := faust/industrial.lib faust/industrial_voice_samples.lib $(ARCH)

# Ardour con interfaccia, con le variabili del wrapper ardour9.
# build/ardour_fix.so (LD_PRELOAD): corregge un crash di Ardour 9.8 all'apertura. L'orologio interno vale 0
# finche' la sessione non e' caricata: un movimento del mouse sulla timeline in quel momento (tipicamente
# subito dopo Start) fa dividere per zero. Vedi tools/ardour_fix.cc.
# ARDOUR_TRY_AUTOSTART_ENGINE: prova ad avviare l'audio con le ultime impostazioni, senza la finestra.
# tools/ardour_audio.py, prima di aprire: nessun altro Ardour aperto e sistema audio PulseAudio (con ALSA
# Ardour si scontra con PipeWire e il computer resta muto).
ARDOUR_GUI = LD_PRELOAD=$(CURDIR)/build/ardour_fix.so ARDOUR_TRY_AUTOSTART_ENGINE=1 \
	GTK2_RC_FILES=/dev/null GTK_PATH=/etc/ardour9:/usr/lib/ardour9 LD_LIBRARY_PATH=/usr/lib/ardour9 \
	ARDOUR_DATA_PATH=/usr/share/ardour9 ARDOUR_CONFIG_PATH=/etc/ardour9 \
	ARDOUR_DLL_PATH=/usr/lib/ardour9 VAMP_PATH=/usr/lib/ardour9/vamp ARDOUR_SELF=ardour9 \
	/usr/lib/ardour9/ardour-9.8.0

.PHONY: help check song song-render song-play song-open da-zero catalogo-gm render play levels midi plugins install-plugins \
	ab ardour-test ardour-open clean need-name

help:
	@echo "Canzoni (songs/<nome>.py), il giro uguale per tutte:"
	@echo "  make song NAME=x         MIDI, voce, render coi plugin, sessione Ardour, export e confronto"
	@echo "  make song-render NAME=x  solo fino al render (ascolto veloce)"
	@echo "  make song-play NAME=x    ascolta renders/x/mix.wav"
	@echo "  make song-open NAME=x    apre la sessione in Ardour (audio PulseAudio, parte da solo)"
	@echo "  make da-zero NAME=x      prova da zero (sorgenti puliti, casa vuota): il giro e' solo script?"
	@echo "  make catalogo-gm         i 128 suoni e le 31 batterie General MIDI da ascoltare, con l'elenco"
	@echo
	@echo "Plugin e strumenti:"
	@echo "  make check            controlla gli strumenti installati"
	@echo "  make plugins          compila i faust/industrial_*.dsp cambiati in build/lv2/"
	@echo "  make install-plugins  li copia in $(LV2_DIR) (Ardour li vede al riavvio)"
	@echo "  make ab               confronta i plugin con lo sketch di industrial, suono per suono"
	@echo
	@echo "Sketch di industrial (il pezzo nato prima del giro comune):"
	@echo "  make render / play / levels / midi    sketches/$(SKETCH).py e i suoi MIDI"
	@echo "  make ardour-test      sessione Ardour, export e confronto con lo sketch"
	@echo "  make ardour-open      apre quella sessione"
	@echo "  make clean            cancella render e build"

check:
	@bash tools/check_env.sh

# ---------------------------------------------------------------- canzoni
need-name:
	@test -n "$(NAME)" || { echo "manca il nome: make $(MAKECMDGOALS) NAME=<canzone in songs/>"; exit 1; }

song: need-name install-plugins build/lv2render
	uv run tools/song.py $(NAME)

song-render: need-name install-plugins build/lv2render
	uv run tools/song.py $(NAME) --solo render

song-play: need-name
	pw-play renders/$(NAME)/mix.wav

# i suoni General MIDI di FluidR3 da ascoltare: renders/catalogo_gm/mix.wav ed elenco.txt (vedi tools/catalogo_gm.py)
catalogo-gm: install-plugins build/lv2render
	uv run tools/catalogo_gm.py

# prova che il giro e' replicabile solo con gli script: sorgenti puliti, casa vuota (vedi tools/da_zero.sh)
da-zero: need-name
	bash tools/da_zero.sh $(NAME)

song-open: need-name build/ardour_fix.so
	@python3 tools/ardour_audio.py
	$(ARDOUR_GUI) $(CURDIR)/renders/$(NAME)/ardour/$(NAME).ardour

build/ardour_fix.so: tools/ardour_fix.cc
	@mkdir -p build
	g++ -O2 -Wall -shared -fPIC -o $@ $< -L/usr/lib/ardour9 -ltemporal -Wl,-rpath,/usr/lib/ardour9

# ---------------------------------------------------------------- plugin
# i campioni della voce di industrial dentro il plugin (i plugin LV2 di Faust non leggono file audio)
faust/industrial_voice_samples.lib: tools/make_voice_lib.py $(wildcard samples/voce_*.wav)
	uv run tools/make_voice_lib.py

# copia dell'architettura LV2 di Faust con due correzioni (memoria, tempo delle note: vedi lo script)
$(ARCH): tools/patch_faust_lv2.py
	python3 tools/patch_faust_lv2.py

# un plugin si ricompila solo se cambiano il suo .dsp, la libreria o l'architettura
build/lv2/%.lv2/manifest.ttl: faust/%.dsp $(LIBS)
	@mkdir -p build/lv2
	@echo "== $<"
	@rm -rf build/lv2/$*.lv2 faust/$*.lv2
	FAUSTLIB=$(CURDIR)/build/faust-arch faust2lv2 $<
	@mv faust/$*.lv2 build/lv2/

$(LV2_DIR)/%.lv2/manifest.ttl: build/lv2/%.lv2/manifest.ttl
	@mkdir -p $(LV2_DIR)
	@rm -rf $(LV2_DIR)/$*.lv2
	cp -r build/lv2/$*.lv2 $(LV2_DIR)/

plugins: $(PLUGINS:%=build/lv2/%.lv2/manifest.ttl)

install-plugins: $(PLUGINS:%=$(LV2_DIR)/%.lv2/manifest.ttl)

# piccolo host LV2: suona i plugin installati da un file di eventi MIDI, senza DAW (vedi tools/lv2render.c)
build/lv2render: tools/lv2render.c
	@mkdir -p build
	cc -O2 -Wall -o $@ $< $$(pkg-config --cflags --libs lilv-0) -lm

ab: faust/industrial_voice_samples.lib
	uv run tools/ab_kit.py
	uv run tools/ab_synth_voice.py

# ---------------------------------------------------------------- sketch di industrial
render:
	uv run sketches/$(SKETCH).py

play:
	pw-play renders/$(SKETCH).wav

levels:
	uv run tools/levels.py

midi:
	uv run tools/export_midi.py

ardour-test: install-plugins midi
	uv run tools/ardour_test.py

ardour-open: build/ardour_fix.so
	@python3 tools/ardour_audio.py
	$(ARDOUR_GUI) $(CURDIR)/renders/ardour/industrial/industrial.ardour

clean:
	rm -rf renders build
