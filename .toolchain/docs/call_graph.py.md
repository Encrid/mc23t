# checks/c/call_graph.py

`call_graph.py` checks the rules C4 and A6 of `docs/contributing/coding_style.md` on the graph of the calls of the project.

```sh
python project.py call_graph [--root <folder>] [--target <target>] [--out <folder>]
```

`check` runs it after `style.py`: `.toolchain/docs/check.py.md`.

## The graph

`call_graph.py` reads the syntax tree of clang for each C source of `src` of each artifact, with the command `dump` of its kind: `.toolchain/docs/code_rewriter.py.md`.
In each tree, it finds each function with a body in `src` or `include`. A `static` function is known by its file and its name, and a different function by its name.
Each reference to a function in a body is an edge of the graph: a call, or the address of the function.
Thus a function that a table of functions holds is in the graph too.

## The checks

| Rule | Fault |
| --- | --- |
| C4 | Each function in a cycle of the graph: `'<name>' calls itself`, or `'<name>' calls itself through <names>`. Each call of `setjmp`, `longjmp` or a name that the C library of a target gives them, such as `_setjmpex` of `aarch64-windows-gnu`. |
| A6 | Each call of `malloc`, `calloc`, `realloc`, `aligned_alloc`, `free`, `strdup` or `strndup` in a file that `[check] init` does not name. |
| A6 | Each call from such a file to a function of `[check] init` that takes memory, directly or through other calls. |

`[check] init` gives the files of the start, with `*`: `.toolchain/docs/project.toml.md`, *[check]*. Its default is an empty list.
A fault is `<path>:<line>: <rule> <what>`. The line of C4 is the line of the function, and the line of a call is the line of the call.

## Exceptions

`[[style.exception]]` excuses a fault of C4 or A6, with the path of the file and the name of the function: `.toolchain/docs/project.toml.md`, *Exceptions*.
`call_graph.py` reads only the exceptions of C4 and A6, and `style.py` reads the others.
`call_graph.py` reports each exception of C4 or A6 that excuses no fault.

## Functions

| Function | Result |
| --- | --- |
| `offset_of(node)` | Gives the first byte of a node of the tree, in the file that holds it, or where a macro expands. |
| `references(node, found)` | Adds each reference to a function in the node to `found`, with its first byte. |
| `has_body(node)` | Tells if a declaration of a function has a body. |
| `defined(root, tree)` | Gives each function of the project that the tree defines, with its references. |
| `key_of(path, name, static)` | Gives the key of a function in the graph. |
| `graph_of(files)` | Gives the functions and the edges of the graph. |
| `cycles(nodes, edges)` | Gives each group of functions that call each other, and each function that calls itself. |
| `allocating(nodes, edges)` | Gives each function that takes memory, directly or through its calls. |
| `line_of(root, path, at, texts)` | Gives the line of a byte of a file. |
| `faults(root, nodes, edges, init)` | Gives the faults of C4 and A6. |
| `excused(listed, rule, path, function)` | Tells if an exception excuses a fault. |
| `main()` | Runs the check. |
