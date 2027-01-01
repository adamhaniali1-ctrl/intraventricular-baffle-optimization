#!/bin/sh
set -eu
s="${SLICER_CONTENTS:-/Applications/Slicer.app/Contents}"
export PYTHONHOME="$s/lib/Python"
export PYTHONPATH="$s/bin/Python:$s/lib/Slicer-5.12:$s/lib/Slicer-5.12/qt-loadable-modules"
export DYLD_LIBRARY_PATH="$s/lib/Slicer-5.12:$s/lib/Python/lib:$s/lib/Slicer-5.12/qt-loadable-modules"
export PYTHONNOUSERSITE=1
exec "$s/bin/python-real" -B "$(dirname "$0")/bridge.py" "$@"
