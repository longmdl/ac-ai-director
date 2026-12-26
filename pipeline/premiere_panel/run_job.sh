#!/bin/bash
# usage: run_job.sh name file.jsx [timeout s]  -> copies into jobs/, waits for the panel, prints the .out
J="${ACD_PREMIERE_JOBS:-$(cd "$(dirname "$0")" && pwd)/jobs}"; n=$1; cp "$2" "$J/$n.jsx"; t=${3:-120}
for i in $(seq 1 $t); do [ -f "$J/$n.jsx.out" ] && [ -f "$J/$n.done" ] && { cat "$J/$n.jsx.out"; echo; exit 0; }; sleep 1; done; echo "TIMEOUT"; exit 1
