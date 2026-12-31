/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

probes.h has the code of each probe of test --branches. It stands before the
first line of a file of the project. So it includes nothing: a header of the
system can depend on a macro that this file sets later. It needs no type of a
header either.

c23_probes_mark      A branch has 2 bytes: one for false, then one for true. A
                     label and the start of a function have only the second.
                     More than 1 thread can come here.

===============================================================================
*/
#ifndef C23_PROBES_H
    #define C23_PROBES_H

static inline void c23_probes_mark(unsigned char *sides, bool value)
{
    if (!__atomic_load_n(&sides[value], __ATOMIC_RELAXED))
        __atomic_store_n(&sides[value], 1, __ATOMIC_RELAXED);
}

#endif
