/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

system.h gives the calls of the system that the changed copies need. It is the
only file that asks which system the code is for.

Each system has the same 4 functions.

1. One tells what the program cannot do and a path, and ends the program. test
   looks for the first words of this text, so the case is red, also if it
   expects a crash.
2. One maps a whole file, to read and to write it. Only an empty file gives
   nullptr. A file that it cannot map stops the program: else its branches are
   lost, and nothing tells that.
3. One puts a line at the end of a file, with 1 write. So programs that end at
   the same time do not mix their lines.
4. One lets another thread run.

===============================================================================
*/
#ifndef C23_SYSTEM_H
    #define C23_SYSTEM_H

    #ifdef _WIN32
        #include "system_windows.h"
    #else
        #include "system_posix.h"
    #endif

#endif
