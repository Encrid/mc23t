# checks/project/standalone_parts.py

`standalone_parts.py` packs each part of the project alone, for the target of this machine. Thus a part that links an archive of a part that its `uses` does not name fails here, before a tag. `check.py` runs it.

```sh
python project.py standalone_parts --root <root>
```

A pack of the whole project builds the archives of every part. Thus it does not find a part that needs an archive of a part that it does not use. The release packs each part alone: `.toolchain/docs/github_workflows.py.md`, *The release*. `standalone_parts.py` does the same.

## Functions

| Function | Result |
| --- | --- |
| `link(source, place)` | Links the folder `place` to `source`: a junction on Windows, else a symbolic link. |
| `unlink(place)` | Removes a link of `link`, and not the folder that it links to. |

## main

`main` does these steps:

1. It reads the parts of `[parts]`. With no part, it writes `no fault in 0 parts`.
2. It finds the target of this machine. With none, it stops: `this machine runs no target of the project`.
3. It stops if the folder `third_party` of the build folder is not there: `<path> is not there: run fetch first`. The build folder is `--out`, or `[build] folder`.
4. It packs each part alone, one after the other, in the order of the names: *alone*. Each pack uses the same folder and the same zig cache.
   The command of an object holds the path of that folder. Thus a pack takes each object that a pack before it compiled.
5. It writes a fault for each part whose pack fails, then `faults: <count>`. Else it writes `no fault in <count> parts`.

## alone

`alone` packs one part into the folder `alone` in the build folder.

1. It empties that folder, and links its `third_party` to the `third_party` of the build folder. On Windows the link is a junction, else a symbolic link.
   Thus the pack reads the fetched files, and finds no archive of a pack before it.
2. It runs `build.py --pack --root <root> --target <target> --part <part> --out <folder>` of `HERE`.
3. It removes the link, then the folder.
4. If the pack fails, the fault is `<part>: the pack of the part alone fails: <line>`. `<line>` is the last line that the pack wrote.
