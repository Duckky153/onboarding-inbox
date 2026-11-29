#!/bin/sh
# Starts the page on this computer (the first free port from 5100 to 5199, this computer only).
cd "$(dirname "$0")" && exec python3 onboard.py serve
