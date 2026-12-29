# .toolchain/tests/cases/commands.toml

The group `commands` checks `project.py`.

| Case | Claim | False variant |
| --- | --- | --- |
| the command build takes the package of a dependency | `build` on the project in `.toolchain/tests/data/dependencies` writes `package.txt`. | `fetch`. |

The other case is a rule case and a table: `.toolchain/tests/data/commands/commands_rule.py <root> <seeds> <case>`.
For each seed, it makes a folder with `.toolchain/tools`. The folder holds a stand-in for each tool of the page `.toolchain/docs/project.py.md`, 3 other tools and `Capital.py`.
Each stand-in writes its arguments, and ends with the status 0, 1 or 3. The file `.toolchain/outside.py` is outside the folder of the tools.
The rule runs `project.py` 80 times for each seed. A run has a command, the name of a tool, or a name that is no tool, and up to 3 more words.

The rule reads the commands from the table of the page:

- a command starts the tool of its row, with the options of the row and then the words;
- the name of a tool starts that tool with the words;
- the tool gets the path of its own file as the name of the program, and `project.py` ends with its status;
- each other name, and no name, stops with `project.py: name a command: ` and the commands in the order of the page.

| Mode of the false input | Cut | Kinds |
| --- | --- | --- |
| `no-first` | `project.py` gives no option of the command. | `command` |
| `no-alone` | `project.py` takes no name of a tool. | `alone` |
| `no-options` | `project.py` drops the words. | `words` |
| `no-program` | The name of the program stays `project.py`. | `command`, `alone` |
| `any-name` | `project.py` takes each name of a file. | `outside`, `capital` |
| `no-file` | `project.py` does not look for the file of the tool. | `unknown`, `nothing` |
| `no-status` | `project.py` drops the status of the tool. | `status` |
