#!/bin/bash
# Builds the transpiler, build/reexc, from the C code in lib/transpiler/. Needs only gcc.
#   ./build.sh new     after a change in src/transpiler/*.rx: makes new C code first
# The transpiler makes the C code from its own .rx files. The new code is kept only when the
# transpiler built from it makes the same code again. Needs GS-REeXPlus beside GS-REeX.
# SPDX-License-Identifier: GPL-2.0-or-later
set -e
cd "$(dirname "$0")"
kept=lib/transpiler

compile() {    # folder with C code, program
    gcc -std=gnu11 -O2 -Wall -Wno-unused-function -Wno-pointer-to-int-cast -I src/runtime -include sys/stat.h "$1/main.c" -o "$2"
}
transpile() {  # transpiler, folder for the C code
    mkdir "$2"
    "$1" src/transpiler/main.rx -I transpiler=src/transpiler -I REeXPlus=../../GS-REeXPlus/REeXPlus/src -s "$2"
}

mkdir -p build
if [ "$1" = new ]; then
    work=$(mktemp -d); trap 'rm -r "$work"' EXIT
    compile $kept "$work/old"
    transpile "$work/old" "$work/first"
    compile "$work/first" "$work/new"
    transpile "$work/new" "$work/second"
    compile "$work/second" "$work/newer"
    transpile "$work/newer" "$work/third"
    diff -rq "$work/second" "$work/third" || { echo "The new transpiler does not make itself again; $kept is unchanged." >&2; exit 1; }
    rm -r lib/transpiler
    cp -r "$work/second" $kept
elif [ $# -gt 0 ]; then
    sed -n '2,3s/^# *//p' "$0" >&2; exit 2
fi
compile $kept build/reexc.new
mv build/reexc.new build/reexc
