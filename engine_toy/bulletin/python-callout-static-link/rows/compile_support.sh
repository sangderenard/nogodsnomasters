#!/bin/bash
# Compile Nodus's own python_row_tool.cpp, unmodified, once. Output stays in WSL home.
N=/mnt/c/dev/Powershell/nodus
mkdir -p ~/callout-link/row && cd ~/callout-link/row || exit 1
time g++ -std=c++20 -O2 -fPIC -DNODUS_PYTHON_ROW_BUILD=1 -I$N -I$N/include -I/usr/include/python3.12 -c $N/src/python_row_tool.cpp -o python_row_tool.o || exit 1
echo "undefined, neither Python nor C/C++ runtime:"
nm -C --undefined-only python_row_tool.o | sed 's/^ *U //' | grep -v "^Py\|^_Py\|^std::\|^__\|^operator\|^mem\|^str\|^vtable\|^typeinfo\|^VTT\|^_Unwind\|^_GLOBAL" | head -40
