# Architecture

What REeX does. It serves [What is this good for?](../../What-Is-This-Good-For.md).

## Name

REeX stands for Reptile Environment Executor, after the reptilian brain: the layer that keeps everything running without conscious thought, as the memory manager does.

Names checked for clashes with existing languages, on the web only, not in trademark registers:

- REX: no language today; REXX (IBM, 1979) was originally called REX.
- Medulla, Limbic, Instinct, Djup, Vakt: no clash found.

Trademark registers, searched on the web only, not in TMview or the USPTO search: no REX trademark for a programming language found. REX word marks exist for software in general, in EUIPO (No. 018945403, Class 9) and USPTO (No. 7414425 and No. 6196265, Class 42; No. 2696900).

## Things

- **Program:** written in REeX pseudo-code, without platform-specific libraries; compiled to native machine code.
- **Driver:** written in REeX, compiled for each platform.
- **Memory manager:** everything goes through it.

## Steps

- Write a program or a driver.
- Compile it.
- Run the program; it manages the drivers and exposes them.

## Rules

- REeX is object-oriented.
- REeX runs on the Raspberry Pi and smaller devices, not on microcontrollers.
- REeX is GPL-2.0-only.
