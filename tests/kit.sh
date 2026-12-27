#!/bin/bash
set -euo pipefail
tests=$(dirname "$(realpath "$0")")
root=$(realpath "$2")
cd "$1"
test -f "$root" && test -f kit/install.py || exit 1
export PYTHONDONTWRITEBYTECODE=1
python3 test_reinstall.py >test_reinstall.log 2>&1
python3 test_stream.py kit >stream.log 2>&1
python3 "$tests/growth.py" "$root" >growth.log 2>&1
touch READY
tail -3 test_reinstall.log
tail -3 stream.log
tail -1 growth.log
