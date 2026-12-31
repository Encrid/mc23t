/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

probes.h has the code of each probe of test --branches. The copy declares the
function before the first line of a file of the project, and includes this
header behind its last line.

c23_probes_mark      A branch has 2 bytes: one for false, then one for true. A
                     label and the start of a function have only the second.
                     More than 1 thread can come here.

===============================================================================
*/
#ifndef C23_PROBES_H
    #define C23_PROBES_H

    #include <stdatomic.h>

static_assert(sizeof(atomic_uchar) == 1, "a side is 1 byte of the file");

static inline void c23_probes_mark(unsigned char *sides, bool value)
{
    atomic_uchar *side = (atomic_uchar *)(void *)(sides + value);

    if (!atomic_load_explicit(side, memory_order_relaxed))
        atomic_store_explicit(side, 1, memory_order_relaxed);
}

#endif
