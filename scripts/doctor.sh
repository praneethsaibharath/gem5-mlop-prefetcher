#!/usr/bin/env bash
# Read-only inspection. Run in your Linux/WSL terminal.
set -u
printf '\nOS / architecture\n'
uname -a
printf '\nTools\n'
for tool in python3 g++ scons runcpu runspec specinvoke; do
    command -v "$tool" || true
done
printf '\nLikely installations under home (bounded depth)\n'
find "$HOME" -maxdepth 6 -type f \( -name gem5.opt -o -name SConstruct -o -name shrc -o -name speccmds.cmd \) 2>/dev/null | head -n 60
if [ "$#" -gt 0 ]; then
    printf '\nSelected gem5 tree\n'
    git -C "$1" describe --tags --always --dirty 2>/dev/null || true
    git -C "$1" rev-parse HEAD 2>/dev/null || true
    git -C "$1" status --short 2>/dev/null || true
    printf '\nPrefetch callback\n'
    grep -A 4 'virtual void calculatePrefetch' "$1/src/mem/cache/prefetch/queued.hh" 2>/dev/null || true
fi
