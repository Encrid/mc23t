# core/check_exceptions.py

`check_exceptions.py` reads the exceptions of each check in one way: `.toolchain/docs/project.toml.md`, *Exceptions*.
The checks `style.py`, `repeated_text.py`, `branch_coverage.py`, `resource_leaks.py` and `environment_variables.py` use it. It is not a command.

## The steps

1. `listed` reads the exceptions of one table, and gives the exceptions with no fault, and the faults of the others.
2. The check gives each fault to its own test of the exceptions. On a match, it calls `used`, which counts the match.
3. `stale` gives a fault for each exception that excuses nothing.

`listed` checks each exception in this order, and gives only the first fault:

1. Each key is `rule`, `path`, `why` or a key of `MORE` for the table.
2. `rule`, `path` and `why` are texts that are not empty.
3. Each key of `KINDS` has its kind, for example a whole number for `line`.
4. The rule is one of the rules that the check gives.

## Constants

| Name | Value |
| --- | --- |
| `NEEDED` | The keys of each exception: `rule`, `path` and `why`. |
| `TOOLCHAIN` | The start of the place of an exception of `toolchain.toml`. |
| `KINDS` | The kind of the value of each optional key. |
| `NAMES` | The name of each kind in a fault. |
| `MORE` | The optional keys of each table. |

## Functions

| Function | Result |
| --- | --- |
| `entries_of(settings, table, root)` | Gives the exceptions of `[[<table>.exception]]` of the configuration. With `root`, it leaves out each exception of `toolchain.toml` whose path matches no file of the root. |
| `path_found(root, entry)` | Tells if the path of an exception matches a file of the root. |
| `place_of(entry)` | Gives the place of an exception, as `.toolchain/docs/shared.py.md`, *The places of the exceptions* tells. |
| `fault_of(entry, table, rules)` | Gives the first fault of an exception, or `None`. |
| `listed(entries, table, rules)` | Gives the exceptions with no fault, each with its count of matches at 0 and its place, and the faults of the others. With no `rules`, the 1 rule has the name of the table. |
| `is_path(entry, path)` | Tells if `path` of the exception matches the path. |
| `is_system(entry, system)` | Tells if the exception applies on the system. |
| `used(entry)` | Counts a match of the exception, and gives true. |
| `excused(entries, rule, path, function)` | Tells if an exception excuses the fault of `rule` in the file `path` and the function `function`. It counts each match. The checks of a style use it. |
| `stale(kept, system)` | Gives a fault for each exception that excuses nothing, on the system. |
