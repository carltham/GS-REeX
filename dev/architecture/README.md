# Architecture

What REeX does. It serves [What is this good for?](../../What-Is-This-Good-For.md).

## Name

REeX stands for Reptile Environment Executor, after the reptilian brain: the layer that keeps everything running without conscious thought, as the memory manager does.

Names checked for clashes with existing languages, on the web only, not in trademark registers:

- REX: Rex is an existing functional language; REXX (IBM, 1979) was originally called REX.
- REeX: no language found; "reex" is an OCaml regular-expression library.
- Medulla, Limbic, Instinct, Djup, Vakt: no clash found.

Trademark registers, searched on the web only, not in TMview or the USPTO search: no REX trademark for a programming language found. REX word marks exist for software in general, in EUIPO (No. 018945403, Class 9) and USPTO (No. 7414425 and No. 6196265, Class 42; No. 2696900). No REeX trademark found; the closest is an application for REEXT (USPTO serial 98394668, software development).

## Things

- **Program:** written in REeX.
- **Driver:** written in REeX, for one platform.
- **Object:** data and the code that works on it, in one unit.
- **Factory:** creates objects, with memory from the memory manager.
- **Memory manager:** holds all memory.

## Steps

- Write a program or a driver.
- Run the program; it manages the drivers and exposes them.
- Create an object through a factory.

## Rules

- REeX is object-oriented.
- Everything goes through the memory manager only.
- Objects are created only through factories.
- The same program runs on every platform and uses nothing platform-specific; a driver may.
- When memory runs out, the memory manager stops the program, logs the reason, and releases all its memory.
- REeX runs on the Raspberry Pi and smaller devices, down to 32-bit Linux devices, not on microcontrollers.
- REeX is GPL-2.0-or-later, with an exception: a program built with REeX may have any licence, also a closed one.
