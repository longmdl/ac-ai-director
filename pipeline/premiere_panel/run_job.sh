#!/bin/bash
# usage: run_job.sh name file.jsx [timeout s]  -> starts Premiere if needed, runs the job through SUM Bridge, prints its result
python "$(cd "$(dirname "$0")" && { pwd -W 2>/dev/null || pwd; })/premiere_ctl.py" run "$2" --name "$1" --timeout "${3:-120}"
