# my_toolchain

Builds, tests and checks a project of C with 1 command each, and with nothing to install but Python.

## Security

Report a vulnerability in private: https://github.com/Encrid/mc23t/security/advisories/new.
Do not write a vulnerability in a public issue.

## Install

Python 3.11.4 or a later version, and git. `fetch` gets the pinned compiler.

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
| `docs/settings.md` | What a project states. |
| `docs/csharp.md` | The same for code of C#. |
| `docs/cases.md` | How to write a case of the tests. |

A project never changes my_toolchain, and holds no copy of a tool: `docs/settings.md`.

A tool only prints, and never sends anything. `fetch` reads the network.

## Contributing

Report a bug or ask for a change in an issue: https://github.com/Encrid/mc23t/issues.
Before the first pull request, sign `cla.md`: `docs/agreement.md`.

`guidelines/readme.md` lists the rules for the code, the documents, the tests and the commits. The tools here check them.

A change of a rule and of its check is 1 commit.

## License

The GNU Affero General Public License, version 3 only. The file `license` holds the text.
