#!/usr/bin/env bash
set -uo pipefail

# Busy while ZINC has Qwen4 loaded, or is loading it.
#
# A PC that suspends with the model on the card may not get it back. llama-swap starts ZINC for a request and ends it an hour after the last
# one (ttl in files/htpc-01/zinc/llama-swap.yaml.j2), so ZINC runs exactly as long as the model is there. llama-swap itself runs on, and
# doesn't count.
#
# Exit 0 = busy (hold the inhibitor), exit 1 = idle.

pgrep -f '^/usr/local/bin/zinc serve ' > /dev/null
