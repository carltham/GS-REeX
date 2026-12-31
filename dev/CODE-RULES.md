# Code rules

How code in the REeX family is written. They apply to every `.rx` file, the examples too. The first of all is KISS: nothing in the code is more than needed.

## What the transpiler checks

A program that breaks one of these is not built.

- **No functions.** There are only methods in classes. A method called without an object, as `count()`, is one of `this`. Only `print` and `platform` are built in.
- **Main.** A program starts with `class Main`, which has `factory create()` without parameters.
- **Factories.** An object is created only through a factory.
- **Private.** A private class is used only in its own file, and a private method only by its own class.
- **One class in a file.** A file has one public class or interface. Private ones may be beside it.
- **Names of files.** A file is named as its class, with a small first letter: `Door` is in `door.rx`. Only the file with `Main` has another name.
- **What a file is for.** A file starts with a comment.
- **Imports.** A file imports each file whose classes and interfaces it names, and no other. The import is written without `.rx`.
- **What a list holds.** A `List<Door>` holds only doors. It holds objects, not numbers or other lists.
- **Methods with the same name.** They are told apart by the types of their parameters. A call has to fit one of them. A method that takes the place of another returns the same type.
- **Lambdas.** `() => { }` is an object of an interface with one method, which takes nothing and returns nothing, such as `Runnable` in REeX+. It can read the variables outside it, but not change them.

## What is up to whoever writes

- **One class, one concern.** A class that does two things is divided.
- **Folders.** Files are grouped in folders by concern. A program has a folder of its own, with its `main.rx`.
- **Classes, not kinds.** What is done in several ways has a class for each, with a base class or an interface in common, not a number or a text that chooses.
- **Lists.** Several objects are kept in a `List`, and gone through with `for (door of doors)`. A list is never written by hand, with objects that point to the next one.
- **A thing is whole.** A class that describes a thing keeps its fields, its columns in a database and its JSON together.
- **Comments.** They are in English, and short. The one that a file starts with says what the file is for, and its licence.

## Code in C

- **The transpiler's own is checked in.** `REeX/lib/transpiler/` is what gcc builds the transpiler from. After a change in `REeX/src/transpiler/` it is made anew with `./build.sh new`. The built program is not checked in.
- **All other can be read.** `reexbuild` leaves it in `build/c/`, a file for each `.rx` file in the same folders. Git leaves it out.

## Words

- `reexc` is the transpiler, from REeX to C. gcc is the compiler.
