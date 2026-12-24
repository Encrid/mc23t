# .toolchain/tests/cases/messages.toml

The group `messages` checks `.toolchain/tools/messages.py`.

The first case is a rule case and a table: `.toolchain/tests/data/messages/rules.py <root> <seeds>`. Each line of its input is a mode, and each row runs 1 mode.
It runs `check_messages` of `messages.py` in its own process, on files in memory: `ours` gives the files of the project, and `config_of` gives `[test] writers` and `[messages] own` of 6.
For each seed, it makes 24 projects with xorshift. A project has some of the writers `say`, `warn` and `note`, or none, and 1 to 3 files of `src/a.c`, `src/b.c`, `include/g.h`, `tests/t.c` and `src/n.txt`.
A file holds 1 to 3 calls of a writer, of `puts` or of a name that ends with a writer, at times with no string. A format is words, conversions, `%%`, quotes, a backslash before `t`, `n` or a quote, a quote before a parenthesis, and parentheses, at times with a new line in it or at its end, in 1 to 3 strings.
The output of the cases and the documents `readme.md`, `docs/extern`, `docs/usage` and `docs/other` hold some of the messages, with texts for the conversions, at times with a changed word. At times the output is not there, and at times `mine` leaves out `src/b.c`.
The first 2 projects of each seed are forced: the writer `say`, the file `src/a.c`, the output of the cases, and no `mine`. Their first call is `say` with a string, with a format of 6 own characters, and of 5.

The rule: `check_messages` writes the faults of `.toolchain/docs/messages.py.md` in the order of the files and the calls, and the count. It matches each message as *The format* tells, with a matcher of `rules.py` and not a regular expression.
For each mode, it writes `seed <n>: the messages: <fault>` for each project that breaks the rule. Then it writes `the reach of <kind>: <n>`, the count of the projects of each kind, and `the messages: <n> seeds, <n> fail`. It also writes the line `inputs:`.
A row claims 0 faults, and a reach of 1 or more for the kind of its part. Thus a cut that the seeds do not reach fails its row too.
The input of each row is `kept`, and its false input is a mode that cuts 1 part of `messages.py`. The rule writes `the cut <mode> finds no text of messages.py to change` if the file no longer holds that part.

| Kind | The projects |
| --- | --- |
| `concat`, `escape`, `trailing`, `paren-in-string` | A format in 2 or 3 strings, with a new line in it, with a new line at its end, or with a parenthesis that does not close. |
| `few-own`, `own-limit` | A format of fewer than 6 own characters, or of 6. |
| `conversion`, `percent` | A format with a conversion, or with `%%`. |
| `written-format`, `macro` | A format with `%%s`, or with `%" PRIu32` in place of `%u`. |
| `backslash-n`, `backslash-quote` | A format with a backslash before `n`, or before a quote. |
| `lone-quote` | A format with 1 quote and then a parenthesis. |
| `extern-doc`, `usage-doc` | A message that only a document of `docs/extern`, or of `docs/usage`, quotes. |
| `no-writers`, `include`, `mine`, `prefixed` | No writers, a message in `include`, a file that `mine` leaves out, and a call of a name that ends with a writer. |
| `other-call` | A call of a function that is not a writer, in a file that the check reads. |
| `no-said`, `unwritten`, `unquoted` | No output of the cases, a message that no case wrote, and a message that no document quotes. |

| Mode of the false input | Cut |
| --- | --- |
| `no-concat` | The format is the first string only. |
| `no-unescape` | `\n` stays as 2 characters. |
| `old-order` | The escapes go in 3 passes, `\"`, then `\n`, then `\\`, as before the fix. |
| `no-strip` | The white space at the ends of the format stays. |
| `no-quoted` | A parenthesis in a string counts. |
| `no-own`, `own-limit` | No limit of own characters, or a format of 6 own characters is no message. |
| `no-conversion` | A conversion matches no text. |
| `no-percent` | `%%` matches 2 characters. |
| `no-written` | `%%s` matches the character `%` and then `s`. |
| `no-macro` | A macro ends the format. |
| `no-extern`, `no-usage` | No document of `docs/extern`, or of `docs/usage`, counts. |
| `no-writers` | A project with no writers checks each call. |
| `no-include` | No header of `include` counts. |
| `no-mine` | `mine` leaves out no file. |
| `no-said` | No check that the output of the cases is there. |
| `no-boundary` | A name that ends with a writer is a writer. |
| `no-quote-check` | No check of the documents. |
| `any-name` | Each function is a writer. |
| `no-backslash-skip` | A backslash in a string does not keep the next quote in the string. |
| `line-from-0` | The line of a message counts from 0. |

The other cases write a small project into `{case}/p` with `files`. In this document, each path of the small project starts with `{case}/p`.

| File | Content |
| --- | --- |
| `{case}/p/project.toml` | `[test] writers` names the writer `say`. |
| `{case}/p/src/p.c` | One call of `say`, on the first line. |
| `{case}/out/{target}/said.txt` | The output of the cases. |
| `{case}/p/readme.md` | The text that quotes the messages. |

| Case | Claim | False variant |
| --- | --- | --- |
| a message that no case wrote | `messages.py --root {case}/p --out {case}/out` runs. The format is `"the file %s is not there\n"`, and the output has a different text. `messages.py` writes `src/p.c:1: no case wrote: the file %s is not there`. | The output has `the file a.txt is not there`. |
| the messages after the cases | `test.py` runs on the small project. Its one case writes `the file a.txt is not there`. Then `test.py` writes `no fault in 1 messages`. | The readme does not quote the message. |

The last case runs `test.py`, and not `messages.py`. Its `folders` copy the group `.toolchain/tests/data/messages/said.toml` into `{case}/p/tests/cases`.
That group has one case, which writes the message.
