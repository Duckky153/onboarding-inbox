#!/bin/sh
# Every test, with no model key.
cd "$(dirname "$0")" && env -u ANTHROPIC_API_KEY -u ANTHROPIC_AUTH_TOKEN python3 -m unittest discover -s tests -p "test_*.py" "$@"
