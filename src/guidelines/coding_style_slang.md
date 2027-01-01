# Coding style of Slang

Slang obeys `code.md`, `coding_style.md` and this page. The limits of a line, of a function and of a file are those of C.
These rules of `coding_style_c.md` hold too: V4, V5, C4, C5, A4, H5 and H6.

This page gives only the form that a shared rule has in Slang. It has no rule that is only for shaders.
`python project.py slang_style` checks the page.

## G - The global scope

### G4 - The global variables

A constant is `static const`, and its name is in upper case. A `static` variable with no `const` is refused.

A parameter of a shader is no global variable of this rule: the program of the processor gives it.
A `groupshared` variable is none either: it is the only memory that a group of threads shares.

```c
static const uint GROUP_SIZE = 8;

RWStructuredBuffer<float> values;
groupshared float sums[GROUP_SIZE];
```

## F - The functions

### F2 - The names of the functions

An interface of the standard library fixes the names of its functions and of its types, for example `lessThan` and `Differential`.
Write them in an `extension` that adds only such interfaces. Each other name obeys F2 and V1.

```c
extension box_t : IComparable {
    bool equals(This other)
    {
        return (side == other.side);
    }
}
```

### F4 - The number of lines

`get` and `set` are functions, with the brackets and the limit of a function.
A lambda holds 1 expression. The lines of a longer one count for no function, so give it a name.

### F5 - The arguments

`void` stands for no argument, also in `__init(void)`.
A structure is a copy, since a shader cannot give the address of a variable of a function.

### F8 - The assertions

A shader has no assertion that runs, so no length asks for one. `static_assert` examines a constant.

## L - The layout in a function

### L4 - The curly brackets

The bracket of a type, of a `cbuffer` and of a `property` is at the end of its line. A member is 1 level deeper than its type.
An attribute has a line of its own, above what it describes, or stands before it on the same line.

## V - The variables and the types

### V1 - The names of the identifiers

Each type has `_t` at the end of its name, as in C and C++. This also holds for an interface, a `typealias`, an `associatedtype` and a generic parameter of a type.
A generic parameter that is a value has no `_t`, for example `let count : int`. A `cbuffer` and a `namespace` are no types.
Thus each name with a capital letter comes from the language.
An entry point is a function, so its name has a verb.

```c
item_t get_larger<item_t : IComparable>(item_t first, item_t second)
{
    return (first.lessThan(second) ? second : first);
}
```

## C - The control structures

### C4 - Recursion

slangc refuses a recursion that an entry point reaches. The check finds the others in a file, but not between functions that share a name.

## A - The advanced rules

### A2 - The types

`int` and `uint` have 32 bits in Slang, so they are types of fixed width. `unsigned`, `short` and `long` are refused.

### A4 - The warnings

`#pragma warning` is refused, since it turns off a warning that the build makes an error.

## H - The files

### H3 - The macros

`static const` takes the place of `constexpr`.

### H6 - The place of the imports

`module`, `import` and `#include` come before the first declaration.
A file that no program imports is a fault, since no compiler reads it.

## The rules with no place in Slang

G5, F7, A1, A3, H1 and H2 speak of headers, of results that a caller drops, of pointers and of atomic types of C.
A header that a shader shares with a program is a file of C or C++, so it follows the rules of that language.
It also compiles alone in Slang. `#ifndef __SLANG__` keeps an include of the C library away from the shader.
