# .toolchain/runtime/windows_guard.c

This file gives the guard of the stack to the programs and the shared libraries of the 2 targets of Windows.
`guard` of `[targets.<target>]` adds it: `.toolchain/docs/toolchain.toml.md`, *[targets.\<target\>]*.
`.toolchain/runtime/windows_guard.h` declares its items.

## Why

`-fstack-protector-strong` puts a guard in each frame that holds an array, and checks it before the function returns.
The compiler reads the guard from `__stack_chk_guard`, and calls `__stack_chk_fail` when the guard changed.
On Windows, zig gives these 2 items from compiler_rt: the guard is a constant, and the failure is a panic.
`docs/contributing/decisions.md`, *The guard of the stack*, records the choice.

## The guard

The value of `__stack_chk_guard` is a constant until the binary loads.
Then `fill_guard`, a constructor of priority 101, fills it with 8 random bytes of `ProcessPrng` of `bcryptprimitives.dll`.
`ProcessPrng` is the random source of Windows 10 and later, and it cannot fail.
`fill_guard` has no guard itself, because the guard changes while it runs.

## The failure

`__stack_chk_fail` calls `RaiseFailFastException` of `kernel32.dll` with no record.
The process stops at once, with the status 0xC0000602, and no handler of the program runs.

## Functions

| Function | Result |
| --- | --- |
| `fill_guard` | Fills `__stack_chk_guard` from `ProcessPrng`, when the binary loads. |
| `__stack_chk_fail` | Stops the process with `RaiseFailFastException`. |
