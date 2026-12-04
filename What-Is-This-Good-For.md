# What is this good for?

REeX (Reptile Environment Executor) is a pseudo-code coding framework, an object-oriented C or an ultralight C++, for the Raspberry Pi and smaller devices. It is for three things only: writing low-level drivers, managing these drivers, and exposing an interface to them. Unlike C++, it is not meant for everything.

**Target audience:**

Software development managers, from one working for themselves up to a company like IBM.

1. **Object-oriented.**
   - **Objects:** data and the code that works on it belong together, in one unit with its own identity.
   - **Encapsulation:** an object's inner state is hidden; others reach it only through its methods.
   - **Polymorphism:** the same call runs different code depending on the object's actual type, decided while the program runs.
   - **Classes:** a class is the blueprint for its objects.
   - **Inheritance:** a class builds on another class and reuses its code.
   - **Interfaces:** a contract saying which methods an object must have, without saying how.
2. **Small devices.** Runs on the Raspberry Pi and on smaller devices, down to 32-bit Linux devices. Not on microcontrollers.
3. **Memory safe.** Everything in REeX goes through a memory manager only.
   - Objects are created only through factories.
   - When memory runs out, the reason is logged, the application stops, and all its memory is released.
4. **As open source as Linux.** Under the same licence as Linux, GPL-2.0-only.
5. **Compiled to native machine code.**
   - REeX programs are written in object-oriented pseudo-code only: no platform-specific libraries. They are compiled to native machine code.
   - Drivers are also written in REeX. They are compiled on each platform separately, with the platform's libraries when necessary.
   - The same REeX program manages the drivers on every platform.
6. **Easy.** As easy to understand and use as Java, without Java's heaviness.
