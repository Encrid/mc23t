# Project Name

One line that tells what the project does.

## Security

Report a vulnerability in private: https://github.com/Encrid/mc23t/security/advisories/new.
Do not write a vulnerability in a public issue.

## Install

Python 3.11.4 or a later version.

## Usage

| Command | Result |
| --- | --- |
| `python project.py fetch` | Downloads what the build needs. |
| `python project.py build` | Builds the project. |
| `python project.py pack` | Packs the build for a release. |
| `python project.py test` | Runs the tests. |
| `python project.py test --break` | Runs the tests with their claims made false. Each test must fail. |
| `python project.py test --branches` | Runs the tests on a build with probes. Each branch of the code must run. |
| `python project.py test --leaks` | Runs the tests on a build with counts. Each test must give back what the code takes. |
| `python project.py check` | Checks the project. |
| `python project.py clean` | Removes what the build made. Keeps what `fetch` downloaded. |
| `python project.py distclean` | Removes the folder `build`, also what `fetch` downloaded. |

## Contributing

Report a bug or ask for a change in an issue: https://github.com/Encrid/mc23t/issues.

| Document | Content |
| --- | --- |
| `docs/contributing/needs.md` | The needs that each decision meets. |
| `docs/contributing/decisions.md` | The steps of a decision. |
| `docs/contributing/coding_style.md` | How to write the C code. |
| `docs/contributing/coding_style_python.md` | How to write the Python code of the tools. |
| `docs/contributing/coding_style_cxx.md` | How to write the code of C++. This guide is a work in progress, and no tool checks it. |
| `docs/contributing/documentation_style.md` | How to write the documents. |
| `docs/contributing/tests.md` | The method of the tests, and how to write them. |
| `docs/contributing/commits.md` | How to write a commit. |
| `docs/contributing/pull_request.md` | How to write a pull request. |
| `docs/contributing/agreement.md` | The agreement `cla.md`, which each contributor signs. |
| `.toolchain/docs/check.py.md` | The tools that check the project, and what each one refuses. |
| `.toolchain/docs/handwritten_tests.py.md` | The check that each row of the tests is a rule or states its reason. |
| `.toolchain/docs/copied.py.md` | The check that a copy of a tool is the text that `mc23t` tests. |
| `.toolchain/docs/machine_paths.py.md` | The check that no file holds a path of 1 machine. |
| `.toolchain/docs/unmeasured_files.py.md` | How `test --branches` finds a file that it cannot measure. |

## License

The GNU Affero General Public License, version 3 only. The file `license` holds the text.
Each source of third-party code has its notice in `third_party/<source>/license`.
