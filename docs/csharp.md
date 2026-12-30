# C#

This page tells what a project with code of C# states, and which tools read that code. `guidelines/coding_style_csharp.md` gives the rules.

## The start

`[project] languages` names the languages: `["csharp"]`, or `["c", "csharp"]`. `python project.py new <folder> --language csharp` makes such a project.
`fetch` then gets the pinned SDK of .NET and the analyzers. Nothing of the machine is used.

2 kinds compile C#: `csharp_program` and `csharp_library`. Each gives `<name>.dll`. `link` takes the library of another artifact, which stands above it in the list.
The debug build checks each sum of numbers, and defines `DEBUG`.

```toml
[[artifact]]
name = "game"
kind = "csharp_library"
sources = ["src/**/*.cs"]

[[artifact]]
name = "matter"
kind = "csharp_program"
test = true
sources = ["tests/Matter.cs"]
link = ["{out}/game.dll"]
```

Each file of C# belongs to an artifact. Else no type in it is known, so it is a fault.
An engine that compiles a game itself needs a kind of the project. Its sources and links have the same form.

## [csharp]

A project with an engine states where the engine is. A project with no engine needs no key.

| Key | Value |
| --- | --- |
| `references` | The patterns of the libraries of the engine. |
| `usings` | The namespaces that the compiler of the engine opens in each file. |
| `outside` | The only folder that uses these libraries. A type that holds only numbers is free: D19. |
| `framework` | The folder of the framework. Only it starts a thread: D14. |
| `rules` | The patterns of the rules that the project adds. |

```toml
[csharp]
references = ["{build}/engine/bin/managed/Sandbox.*.dll"]
outside = "src/Code/Platform"
framework = "src/Code/Framework"
rules = ["tools/rules/*.cs"]
```

An own rule is a static class in the namespace `Syntax`, with the name of its file. It has `public static void Read( SyntaxNode node, Report report )`, and calls `report.Add( rule, node, what )`.
It can only add faults. The names of our rules, such as `D1`, are not free.

## The checks

| Tool | What it finds |
| --- | --- |
| `csharp_style` | The rules D, S1, L1 and AV2310. The rules about the design of a game hold only in `src`. |
| `csharp_analyzers` | The rules AV, CA, CS, IDE and N, with the analyzers of the SDK and of the C# guidelines. |
| `layers` | A use of a layer above, and a circle of files, as for C. |
| `shader_comments` | A comment in a shader. |

D13 starts from the functions that run in each frame. These are the functions of a type `*System` that the code hands to another function, or that no code of the project calls.
A function that overrides one of the engine is a start too. The walk ends at each `Make` and `Grow` function.

## The tests

A test program of C# uses `Toolchain.Rows`, which gives a table the form that `rows.h` gives it in C:

```csharp
using Toolchain;

return Rows.Run( words => words.Length );
```

The case starts it with `{csharp_run}`:

```toml
run = ["{csharp_run}", "{out}/matter.dll"]
```

`test --branches`, `test --leaks` and the failed calls work with a changed copy of the code, as in C.

- `[leaks]`: an object with `Dispose` and a function added to an event count with no setting. `pairs` adds functions. `disposables` names functions whose result needs `Dispose`.
- `[fail.calls]`: the value is a text of C#. A text that starts with `throw` makes the call throw. The functions of `File` that open, read or write are there with no setting.
- A failed call cannot follow `?.` and one more member. Divide such a line.
- A hold works only in C.
