# What is this good for?

REeX (Reptile Environment Executor) is a pseudo-code coding framework, an object-oriented C or an ultralight C++, for the Raspberry Pi and smaller devices. It is for three things only: writing low-level drivers, managing these drivers, and exposing an interface to them. Unlike C++, it is not meant for everything. REeX is built for very low-level coding, such as the NUT drivers.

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
4. **As open source as Linux.** Under the GPL, version 2 or later, like every member of the REeX family.
5. **Compiled to native machine code.**
   - REeX programs are written in object-oriented pseudo-code only: no platform-specific libraries. They are compiled to native machine code.
   - Drivers are also written in REeX. They are compiled on each platform separately, with the platform's libraries when necessary.
   - The same REeX program manages the drivers on every platform.
6. **Easy.** As easy to understand and use as Java, without Java's heaviness.
7. **A family.** REeX is one of a family, each member holding only what its projects need:
   - **REeX+:** programs with no graphical interface. REeX+ needs two things from REeX:
     - **A byte buffer:** made with a given size, with its length, each byte read and written by position, and text literals turned into bytes.
     - **A platform call:** a named platform function called with ints and byte buffers, returning an int.
   - **REeXG:** graphical interfaces, with Qt as the template.
   - **REeXM:** LLM models.

NUTControl, which looks after the UPS connected to this PC, needs REeX for its drivers, to:
- talk to the UPS over USB;
- read the UPS status;
- send device commands to the UPS;
- expose the UPS to NUTControl's REeX+ service.

GSModel, a language model written in the REeX family, needs REeX for its GPU driver, to:
- load compute code onto the GPU and run it;
- place the model's weights in the GPU's memory once, and keep them there;
- read back only the scores for the next token;
- take all the GPU's memory through the memory manager, so that running out of it stops, logs and releases like any other memory;
- expose the GPU to GSModel's REeX+ compute.
