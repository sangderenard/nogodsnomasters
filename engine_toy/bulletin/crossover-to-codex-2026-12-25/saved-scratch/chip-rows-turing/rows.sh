# OUT=<folder of your own> bash rows.sh [--limit=S]: each row in the owner's order, never two compiles at once. ONLY="a b" picks rows.
# Run it from the root of a Turing checkout. It compiles: ask first.
: "${OUT:?set OUT to a folder for the results}"; test -f tools/python_rows/row_order.py || { echo "not a Turing checkout"; exit 1; }
P=C:/dev/Powershell/nodus/module_library/products/house; S=C:/dev/Powershell/nodus/module_library/source/tools; D=C:/dev/Powershell; O=$OUT
OPTS="$*"
run() { n=$1; shift; case " ${ONLY:-$n} " in *" $n "*) ;; *) return;; esac; echo "=== $n $(date +%H:%M:%S)"; python -u tools/python_rows/row_order.py "$@" $OPTS 2>&1 | grep -v "source-evidence\|RuntimeWarning\|_nodus_arena\|pygame"; }
run three_phase_plant $S/generator_engine_chip.pyabi $O engine_abi,engine_cycle_sim,engines,engine_state,pcb
run sheet_cycle $P/sheet-motion/2/module_library/source/tools/fab_chips.pyabi $O fab_kpath,pcb
run sheet_cutter_cycle $P/sheet-motion/1/module_library/source/tools/fab_chips.pyabi $O fab_kpath,pcb
run printer_cycle $P/sheet-motion/0/module_library/source/tools/fab_chips.pyabi $O fab_kpath,pcb
run sampled_visibility $S/_nodus_studio_sampled_visibility.pyabi $O material_db=$D/spectral-analyzer/material_db.py $D/spectral-analyzer
run fabricator_pickup_row $P/fabricator-server/module_library/source/tools/fab_chips.pyabi $O fab_kpath,pcb,server_os,workbench,house_stock,stock
run speaktome_bridge $P/speaktome-bridge/module_library/source/tools/speaktome_bridge.pyabi $O speaktome_mcp.rest=$D/speaktome/speaktome_mcp/rest.py,speaktome_mcp.server=$D/speaktome/speaktome_mcp/server.py $D/speaktome
run energy $S/energy_strategy.pyabi $O pcb
run dt_policy $S/_nodus_dt_policy.pyabi $O
run print_packet "$P/printer-wifi/paper/module_library/chip.office-laser.laser.pyrow/source/tools/office_printer.pyabi" $O pcb
run slime_stage $S/_nodus_slime_stage.pyabi $O
run freight_lift $P/freight-lift/module_library/source/tools/freight_lift_control.pyabi $O actuators,bench,freight_access,machines
run wifi_printer $P/printer-wifi/module_library/chip.filament-printer.radio.pyrow/source/tools/fab_chips.pyabi $O fab_kpath,pcb
run wifi_paper $P/printer-wifi/paper/module_library/chip.office-paper-wifi.radio.pyrow/source/tools/fab_chips.pyabi $O fab_kpath,pcb
echo ROWSDONE
