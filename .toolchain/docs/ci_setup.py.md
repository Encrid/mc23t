# building/ci_setup.py

`ci_setup.py` writes the commands that install the packages of the system on a runner of GitHub, for example a display.
The workflows `ci` and `release` write these commands to a file, and run the file with `bash`, before the step `Fetch`:

```sh
python project.py ci_setup --target <target> > "$RUNNER_TEMP/runner.sh"
bash -e "$RUNNER_TEMP/runner.sh"
```

A pipe into `bash` is not safe: a command that reads its input takes the commands after it, and they never run.

`[ci] packages` lists the packages: `.toolchain/docs/project.toml.md`, *[ci]*.
For a target of Linux, `ci_setup.py` writes `sudo apt-get update`, then 1 `sudo apt-get install -y` with the sorted packages.
With no package, or for a target of another system, it writes nothing. Then `bash` does nothing.

An archive that the cases need is no package. `[[source]]` states it, and `fetch` gets it: `.toolchain/docs/project.toml.md`, *[[source]]*.
A line for `GITHUB_ENV` is a step in the workflow of the project, since the workflows are files of the project.

## Output

Each command has its own line, with the line end of Linux on each system. `bash` reads a carriage return as a part of a command.
The tool stops with these messages:

- `the package <package> of apt has no version: write <package>=<version>`
- `no machine runs the target <target>`

## Functions

| Function | Result |
| --- | --- |
| `installs(packages)` | Gives the 2 commands for the packages, or nothing. |
| `main()` | Reads the options and the settings, and writes the commands. |
