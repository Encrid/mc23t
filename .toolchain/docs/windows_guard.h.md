# .toolchain/runtime/windows_guard.h

This header declares the items of `.toolchain/runtime/windows_guard.c`: `.toolchain/docs/windows_guard.c.md`.

| Item | Content |
| --- | --- |
| `__stack_chk_guard` | The guard of the stack, which the compiler reads in each function with a guard. |
| `__stack_chk_fail` | The function that the compiler calls when a guard changed. |
| `process_prng` | The import of `ProcessPrng` from `bcryptprimitives.dll`. |
| `raise_fail_fast` | The import of `RaiseFailFastException` from `kernel32.dll`. |
