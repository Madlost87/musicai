#!/usr/bin/env bash
# Controlla gli strumenti che servono al giro "sketch Python -> MIDI -> plugin Faust -> Ardour".
# Non installa niente: dice cosa manca e come installarlo (Arch Linux).

ok=0; missing=0
check() {  # check <comando> <a cosa serve> <come installarlo>
    if command -v "$1" >/dev/null 2>&1; then
        printf '  OK      %-14s %s\n' "$1" "$2"; ok=$((ok + 1))
    else
        printf '  MANCA   %-14s %s  ->  %s\n' "$1" "$2" "$3"; missing=$((missing + 1))
    fi
}

echo "Sketch e render"
check uv          "esegue gli script Python"           "curl -LsSf https://astral.sh/uv/install.sh | sh"
check pw-play     "ascolto dei render"                 "sudo pacman -S pipewire"
check espeak-ng   "rigenera i campioni della voce"     "sudo pacman -S espeak-ng"
check fluidsynth  "render di giro.py e techno.py"      "sudo pacman -S fluidsynth soundfont-fluid"

echo "Plugin"
check faust       "compila i .dsp in faust/"           "sudo pacman -S faust"
check faust2lv2   "crea i plugin LV2 per Ardour"       "sudo pacman -S faust lv2"
check g++         "compilatore usato da faust2lv2"     "sudo pacman -S base-devel"
if pkg-config --exists lv2 2>/dev/null; then
    echo "  OK      lv2 (header)   necessari per compilare i plugin LV2"; ok=$((ok + 1))
else
    echo "  MANCA   lv2 (header)   necessari per compilare i plugin LV2  ->  sudo pacman -S lv2"; missing=$((missing + 1))
fi
if pkg-config --exists lilv-0 2>/dev/null; then
    echo "  OK      lilv           mini-host build/lv2render: render delle canzoni coi plugin"; ok=$((ok + 1))
else
    echo "  MANCA   lilv           mini-host build/lv2render  ->  sudo pacman -S lilv"; missing=$((missing + 1))
fi
if [ -f /usr/share/soundfonts/FluidR3_GM.sf2 ]; then
    echo "  OK      FluidR3        strumenti campionati per ACE Fluid Synth di Ardour (il piano)"; ok=$((ok + 1))
else
    echo "  MANCA   FluidR3        strumenti campionati per ACE Fluid Synth (il piano)  ->  sudo pacman -S soundfont-fluid"
    missing=$((missing + 1))
fi

echo "DAW"
if command -v ardour9 >/dev/null 2>&1 || command -v ardour8 >/dev/null 2>&1; then
    echo "  OK      ardour         DAW su Linux"; ok=$((ok + 1))
else
    echo "  MANCA   ardour         DAW su Linux  ->  sudo pacman -S ardour"; missing=$((missing + 1))
fi

echo
echo "$ok presenti, $missing mancanti"
[ "$missing" -eq 0 ]
