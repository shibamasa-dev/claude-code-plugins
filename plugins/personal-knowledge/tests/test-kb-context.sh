#!/bin/bash
# Runs kb-context's script offline against a fictional knowledge base built in a temp dir (see kb_context_cases.py)
# and prints one verdict row per behaviour. Exits with the runner's status, so a crashed runner is a mismatch in
# run-all.sh.
cd "$(dirname "$0")" || exit 1
python3 -I kb_context_cases.py
exit $?
