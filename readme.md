# my_toolchain

Builds, tests and checks a project with 1 command each, and with nothing to install but Python and git.
It knows C, C++, C#, Slang and Python, on Windows and Linux.

## Security

Report a vulnerability in private: https://github.com/Encrid/my_toolchain/security/advisories/new.
Do not write a vulnerability in a public issue.

## Install

Python and git. `project.py` refuses a Python that is too old, and names the version that it needs. A project needs no other thing: it names 1 commit of my_toolchain, and its `project.py` gets it.

A new project comes from a clone of my_toolchain:

```sh
python project.py new <folder> --repository <address> --holder <name> --license <license> --language <language>
```

## Usage

```sh
python project.py fetch
python project.py build
python project.py test
python project.py check
python project.py pack
```

| Page | Content |
| --- | --- |
| `docs/toolchain.md` | The commands, the options and what the tools do. |
| `docs/languages.md` | The languages and the targets, and what each one has. |
| `docs/settings.md` | What a project states. |
| `docs/cases.md` | How to write a case of the tests. |

A project never changes my_toolchain, and holds no copy of a tool: `docs/settings.md`.

A tool only prints, and never sends anything. `fetch` reads the network.

## Guidelines

The rules that the projects share: how to decide, how to write the code and the documents, how to test, and how to contribute.

| Page | Content |
| --- | --- |
| `src/guidelines/needs.md` | The needs that each decision meets. |
| `src/guidelines/decisions.md` | The steps of a decision. |
| `src/guidelines/documentation_style.md` | How to write the documents, and the header of a file. |
| `src/guidelines/tests.md` | How to test. |
| `src/guidelines/commits.md` | How to write a commit. |
| `src/guidelines/pull_request.md` | How to write a pull request. |
| `src/guidelines/code.md` | The rules for code in each language. |
| `src/guidelines/coding_style.md` | The rules that C and C++ share. |
| `src/guidelines/coding_style_c.md` | The rules that only C has. |
| `src/guidelines/coding_style_cxx.md` | The rules that only C++ has. |
| `src/guidelines/coding_style_csharp.md` | How to write C#. |
| `src/guidelines/coding_style_slang.md` | The form that the shared rules have in Slang. |

A project follows these pages on the branch `main`. It links them, and does not copy them. Its readme names the pages that apply to it.
It writes only what is its own: its needs, its targets, its layers and its limits.
No page of a project changes a rule of a page here. If a rule is wrong, it changes here, for each project.

A page tells the rule. The documents of the tools tell the command, the setting and the message.

## Contributing

Report a bug or ask for a change in an issue: https://github.com/Encrid/my_toolchain/issues.
Before the first pull request, sign `cla.md`: `docs/agreement.md`.

Your change follows the pages of *Guidelines*, and the tools here check them.

A change of a rule and of its check is 1 commit.

## License

The GNU Affero General Public License, version 3 only. The file `license` holds the text.
