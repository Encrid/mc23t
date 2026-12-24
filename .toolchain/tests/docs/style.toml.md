# .toolchain/tests/cases/style.toml

The group `style` checks `.toolchain/tools/style.py` and `.toolchain/tools/advanced.py`.

The case is a rule case and a table: `.toolchain/tests/data/style/style_rule.py <root> <seeds> <case>`. *The frame* of `.toolchain/tests/docs/citations.toml.md` gives what each run does.

## The blocks

`.toolchain/tests/data/style/blocks.py` holds short blocks of C. A block with a fault breaks 1 rule in 1 line, and it states the text of the fault. A clean block breaks no rule, but it is almost a fault: a constant with a prefix, an exponent, or a body of 20 lines.
A block is the body of a function, or it stands in a source or in a header.

A project has up to 6 files, 2 of which the tool does not read. The program puts the blocks of a file 1 after the other, so it knows the line of each fault.
It also makes the faults of a whole file: a wrong notice, a header with no guard, 6 functions, a wrong space between 2 functions, and a line of 81 columns.
Each block comes 1 time before a block comes 2 times. A block that no report can show goes back to its deck. Thus the projects of a seed show each fault.

The header `src/d.h` declares some names and types that the sources use. These names are no faults then, or only then.
Each fourth project has exceptions. It takes its blocks from a deck of its own, because an exception hides a fault.
Each rule of a fault gets a right exception there 1 time. From 1 to 3 more excuse a fault, or almost: they name another rule, path or function, or the rule of a different tool.
Some projects have the file `.toolchain/runtime/sweep.h`, for which the toolchain has exceptions of its own.

The rule: `style.py` names each fault that no exception excuses, and no other one. Then it names each wrong exception, and each one that excuses nothing.

The program also reads the code of the 2 tools, and it notes the line of each `say` that runs. Each `say` of the code must run, so a new fault with no block fails.
A different name for `say`, or a fault that goes past `say`, fails too.
The rule of `c23.py` claims the forms of an exception and its place in a file of the configuration, because the 2 tools read them with `exceptions.py`.

## The cuts

| Mode of the false input | Cut |
| --- | --- |
| `longer-line` | A line can have 1 column more. |
| `more-functions` | A file can have 1 function more. |
| `longer-body` | A body can have 1 line more. |
| `no-assertion` | A body can have 1 line more with no assertion. |
| `more-arguments` | A function can have 1 argument more. |
| `more-branches` | An `if` can have 1 branch more. |
| `deeper` | Conditions can be 1 level deeper. |
| `plain-quotes` | The text of a constant with a prefix is code. |
| `digit-quotes` | A separator of digits starts a constant. |
| `no-exponent` | The sign of an exponent is an operator. |
| `no-restrict` | Such a declaration is a statement. |
| `no-label` | A label `__asm` changes nothing. |
| `each-label` | An attribute hides the arguments. |
| `main-width` | The types of `main` are faults. |
| `main-alone` | `main` must be static. |
| `no-export` | An exported function must be static. |
| `no-header` | The headers declare no name. |
| `no-extern` | The headers declare no variable. |
| `typed-pointer` | Only the types of the file itself count. |
| `each-processor` | The `#else` changes nothing. |
| `each-attribute` | Each attribute of a compiler is a fault. |
| `each-builtin` | Each builtin is a fault. |
| `no-tag` | A tag alone is a variable. |
| `no-object` | Only the type counts. |
| `no-local-type` | Only the file scope is read for types. |
| `no-qualifier` | `alignas` hides the type. |
| `only-constexpr` | Each defined variable of a header is a fault. |
| `no-advanced` | `advanced.py` does not run. |
| `each-file` | The files of `third_party` are read. |
| `new-fault` | The tool has a fault that no block has. |
| `other-name` | A new fault goes through a different name of `say`. |
| `past-say` | A new fault goes past `say`. |
| `lost-rule` | An exception for `F4` is wrong. |
| `no-excuse` | An exception excuses nothing. |
| `any-rule` | An exception excuses each rule. |
| `any-path` | An exception excuses each file. |
| `any-function` | An exception for a function excuses the whole file. |
| `each-check` | Each exception is one of `style.py`. |
| `each-tool` | Each exception of the toolchain counts. |
| `no-toolchain` | No exception of the toolchain counts. |
| `no-wrong-entry` | A wrong exception is dropped with no word. |
| `no-stale` | An exception can excuse nothing. |
| `no-order` | The faults are in the opposite order. |
| `no-equal` | A fault with no function has no order. |
| `not-in-check` | `check` does not run `style.py`. |
