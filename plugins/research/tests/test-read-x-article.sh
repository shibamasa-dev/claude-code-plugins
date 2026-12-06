#!/bin/bash
# Runs the read-x-article fetch_x.py tests (offline, fixtures only); test_fetch_x.py prints one verdict row per test.
cd "$(dirname "$0")" || exit 1
python3 -I test_fetch_x.py
