# The languages and the targets

This page tells what a project can write its code in, and where that code runs.

A project can use 1 language or more of them at the same time. No language is the default: `new` asks for it, and each artifact takes it from the endings of its sources.
Each language has the same commands, the same cases and the same shared rules of `src/guidelines/code.md`.

## The languages

| | C | C++ | C# | Slang | Python |
| --- | --- | --- | --- | --- | --- |
| Files | `.c`, `.h` | `.cpp`, `.hpp`, and `.h` with C | `.cs` | `.slang` | `.py` |
| Compiler | zig | zig | The SDK of .NET | slangc | None: the Python that runs the tools |
| Artifacts | `program`, `library`, `archive` | `program`, `library`, `archive` | `program`, `library` | `program`: 1 file of SPIR-V | `file`: 1 source, as it is |
| Rules | `coding_style.md`, `coding_style_c.md` | `coding_style.md`, `coding_style_cxx.md` | `coding_style_csharp.md` | `coding_style_slang.md` | `code.md` |
| Checks of the style | `code_in_trees`, `style`, `compiler_names`, `call_graph`, `data_rows`, `data_loops`, `data_memory`, `dropped_results`, `signed_bits`, `tree_rules`, `clang_tidy` | `code_in_trees`, `cxx_style`, `cxx_constructs`, `included_headers`, `compiler_names`, `data_rows`, `data_loops`, `data_memory`, `dropped_results`, `signed_bits`, `tree_rules`, `clang_tidy` | `csharp_style`, `csharp_analyzers` | `slang_style`, `shader_branches` | `python_style` |
| `test --branches` | Yes | Yes | Yes | Yes | No: the run says so |
| `test --leaks` counts | Memory, and the calls of `[leaks]` | As C | Each object with `Dispose`, each function that an event holds, and the calls of `[leaks.pairs]` | Nothing, since a shader takes nothing that it must free | Nothing: the run says so |
| `[fail]` | Yes | As C | Yes | Nothing, since a shader calls nothing that can fail | No |
| `--debug` | No optimization, all debug information | As C | Also checks each sum, and defines `DEBUG` | The SPIR-V holds its source | No change |
| `--sanitize` | Memory and behavior | As C | No change | No change | No change |

The text of WebAssembly (`.wat`) and Zig are known too. Only the checks of each file read them, for example for the header and the license.
A file of code in another language is a fault, since no check reads it.

An artifact has sources of 1 language. A program in one language loads the library of another one, as each user of that library does.
The rules of C read a header `.h` that a source of C reaches. C++ can include it.

## The objects of C#

`test --leaks` counts an object with `Dispose` until the code frees it. `Close` of .NET frees it too.

A constructor of .NET can take such an object. The new object can own it from then on:

- A parameter `leaveOpen`, `leaveInnerStreamOpen`, `disposeHandler` or `ownsSocket` decides it, with the value that it has in the run. If the call leaves it out, the value that .NET states for it counts.
- A constructor without such a parameter does what .NET states for the type. A reader of a stream frees its stream, and a `NetworkStream` does not free its socket.
- Some types have no such parameter and always free what they get, for example `BufferedStream`, `FileStream` and `StreamContent`. `Freeing` in `src/code/syntax/csharp/change/` has the list. A test tries all public types of .NET, so it tells when a new version of .NET adds one.

The outer object owns the inner one only when its constructor ended. If the constructor throws, the code has to free the inner object.
A class of the project that gives an object to `base` does the same: it owns the object when its whole constructor ended. If its constructor calls `Dispose` of its own object in a line, that frees the inner object too.

For each other constructor, no line shows who frees the object:

- The type is not in the list.
- The constructor comes from an outside library.
- A class of the project gives the object to `base`, and its constructor throws.
- .NET makes a class of the project that gives the object to `base`, so no `new` in the code does it.

The object then counts until the code frees it. If it stays, the report also names the place of the constructor.
An object that goes to a function or a property of .NET counts in the same way until the code frees it.

## The targets

| Target | System | Processor |
| --- | --- | --- |
| `x86_64-windows-gnu` | Windows 10 or later | x86-64 |
| `aarch64-windows-gnu` | Windows 10 or later | ARM64 |
| `x86_64-linux-gnu` | Linux 5.10 or later, glibc 2.31 or later | x86-64 |
| `aarch64-linux-gnu` | Linux 5.10 or later, glibc 2.31 or later | ARM64 |

A machine of `aarch64-windows-gnu` that tests a shader needs Windows 11 with the update of October 2023 or a later one. Its driver comes in archives of zstd, and no older `tar.exe` reads them.

The 4 targets are equal. Each tool runs on each of them, and each of them can build for the others.
A project names its targets in `[project] targets`, and CI runs each gate on a machine of that target.

`--sanitize` runs only on Linux.

A program in C# runs with `System.Globalization.Invariant`, so it sorts and formats a text in the same way on each machine.
A command takes each variable of .NET out of the environment. So a setting of a person, for example `DOTNET_gcServer`, changes no program.
On Linux, C# needs `libstdc++.so.6` and `libgcc_s.so.1` of the system. A command says which one is not there.
