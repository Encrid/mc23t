# .toolchain/tests/cases/license.toml

The group `license` checks `.toolchain/tools/license.py`.
Each case makes a small project in `{case}/p`, and runs `license.py --root {case}/p`.
Its `folders` copy `LICENSES/AGPL-3.0-only.txt` and `cla.md` of this project into `{case}/p`, and the files of `.toolchain/tests/data/license` into folders of `{case}/p`.
Its `files` write the readme and the other files.
In this document, each path of the small project starts with `{case}/p`.

| File | Content |
| --- | --- |
| `.toolchain/tests/data/license/license` | A short text that says that all rights are reserved. It is not the licence. |
| `.toolchain/tests/data/license/LICENSES/AGPL-3.0-only.txt` | The same short text, with the name of the licence. |
| `.toolchain/tests/data/license/reserved.bin` | The byte 0, then the same text. Thus it is not a text file. |

`ours` does not give the files of `tests`. Thus `license.py` does not read these two files in this project.
No case group and no document holds the text of the two files.

| Case | Claim | False variant |
| --- | --- | --- |
| a licence that is not there | `folders` does not copy `LICENSES/AGPL-3.0-only.txt`. `license.py` writes `LICENSES/AGPL-3.0-only.txt is not there`. | `folders` copies `LICENSES/AGPL-3.0-only.txt`. |
| a licence that is not the published text | `folders` copies `.toolchain/tests/data/license/LICENSES/AGPL-3.0-only.txt` into `{case}/p/LICENSES`. `license.py` writes `LICENSES/AGPL-3.0-only.txt is not the published text of the licence`. | `folders` copies `LICENSES/AGPL-3.0-only.txt` of this project. |
| a file that says that all rights are reserved | `folders` copies `.toolchain/tests/data/license/license` into `{case}/p/src`. `license.py` writes `src/license:1: says that all rights are reserved`. | `folders` copies nothing into `{case}/p/src`. |
| a file of third_party | `folders` copies `.toolchain/tests/data/license/license` into `{case}/p/third_party/zlib`. `license.py` ends with 0. | `folders` also copies it into `{case}/p/src`. |
| a file of tests | `folders` copies `.toolchain/tests/data/license/license` into `{case}/p/tests`. `license.py` ends with 0. | `folders` also copies it into `{case}/p/src`. |
| a file that is not text | `folders` copies `.toolchain/tests/data/license/reserved.bin` into `{case}/p/src`. `license.py` ends with 0. | `folders` copies the text file into `{case}/p/src` in place of it. |
| a source with no notice | `{case}/p/third_party/zlib/fix.patch` is there, and its notice is not there. `license.py` writes `third_party/zlib/license is not there`. | The notice is there. |
| a notice that the readme does not name | `license.py` writes `readme.md does not name third_party/zlib/license`. | The readme names the notice. |
| an agreement that is not there | `folders` does not copy `cla.md`. `license.py` writes `cla.md is not there`. | `folders` copies `cla.md`. |
| an agreement that the readme does not name | `license.py` writes `readme.md does not name cla.md`. | The readme names `cla.md`. |
