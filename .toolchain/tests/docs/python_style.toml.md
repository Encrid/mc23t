# .toolchain/tests/cases/python_style.toml

The group `python_style` checks `.toolchain/tools/python_style.py`.
Each case runs it on a project of `.toolchain/tests/data/python_style`, with the limits of `.toolchain/toolchain.toml`.

| Project | Content |
| --- | --- |
| `bad` | `tools/bad.py` breaks each rule from P2 to P7. `tools/other.py` defines `reader` too. `.toolchain/tools/thing.py` has a function `go` that its document does not name. |
| `good` | `tools/good.py` obeys each rule, with an import of the system in an `if`. |
| `excused` | `tools/one.py` has a long line. An exception of P2 excuses it, and an exception of P3 excuses nothing. |

| Case | Claim | False variant |
| --- | --- | --- |
| the size of a line and of a function | A line of 126 columns, and a function of 42 lines. | The project `good`. |
| the imports | An import out of order, an import after the code and an import in a function. | The project `good`. |
| the forms of the names | A name of the module, an argument and a function with a wrong form. | The project `good`. |
| a name of a function in two files, and an argument that takes it | A fault of P6 in each of the 2 files, and 1 for the argument `reader`. | The project `good`. |
| the calls to the system | `except:`, `open` with no `encoding`, and `shell`. | The project `good`. |
| a function of a tool with no row in its document | A fault of P8 for `go`, and 15 faults in all. | The project `good`. |
| an exception excuses a long line, and an exception that excuses nothing | Only the exception of P3 is a fault. | The project `bad`. |
| the tools of the template | No fault in the Python files of the template. | The project `bad`. |
