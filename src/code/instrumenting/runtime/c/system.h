/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

system.h gives the calls of the system that the changed copies need. It is the
only file that asks which system the code is for.

Each system has the same 3 functions. The first one maps a whole file, to read
and to write it. The second one puts a line at the end of a file. The third one
lets another thread run. A line goes out with 1 write, so programs that end at
the same time do not mix their lines.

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
