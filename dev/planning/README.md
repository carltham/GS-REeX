# Planning

How REeX is built, against [the architecture](../architecture/README.md).

## What REeX is made for

REeX is made to rewrite all of NUT (Network UPS Tools), so that the rewritten NUT becomes the next industry standard.

## Compiling

REeX compiles to native machine code, possibly by transpiling to C first, or by using the same compilers as C.

## Memory

The memory manager frees an object automatically when nothing uses it any more, by counting references.
