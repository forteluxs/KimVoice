#!/bin/sh
# The pinned ACE client writes threads=4 even on a two-core affinity mask.
# Pass the selected count through the native CLI, preserving the private socket.
set -eu
exec "$KIMVOICE_ACE_BINARY" "$@" --threads "$OMP_NUM_THREADS"
