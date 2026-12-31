/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

branches.h writes the branches that a program reached into the file that
C23_BRANCHES names. The probes of test --branches add it to each file, and a
host of wasm modules includes it. The file is mapped, so a branch stays also
after abort. A program calls it from 1 thread at a time.

c23_branches_file_t           The caller gives it, and it starts empty. Each
                              source with probes has 1, for all its headers.
c23_branches_map              It maps the file once, and tries no second time.
c23_branches_keep             It sets a byte of the file, from start on, for
                              each byte that is not 0. If the range passes the
                              end of the file, it gives nullptr. So a host can
                              give it the bytes of a module it does not trust.
c23_branches_keep_own         The same for the probes of a program. The file is
                              made for them, so a range that passes its end
                              stops the program. It gives nullptr only if the
                              run counts nothing.

What a host of wasm modules does:

A wasm module has no file and no environment. So a module of a test build keeps
its results in an area of its memory. The constant global C23B_BRANCHES is the
address of the area in the exported memory. The host runs no code of the module
to read it. A module of a normal build has no such global.

The area is 7 words of 4 bytes, the low byte first:

    version         1. For another version the host does nothing.
    branches        The first chunk of branches.
    branches_end    The end of the last one.
    counts          The first chunk of counts.
    counts_end      The end of the last one.
    plan            The place for the calls that must fail.
    room            Its size in bytes.

A chunk of branches starts at a multiple of 4. It is the word bits, the word
start, then as many bytes as bits tells. A chunk of counts starts at a multiple
of 8. It is the word slots, the word length, then as many signed integers of 8
bytes as slots tells. The path of length bytes and a byte 0 follow. A word 0 in
the place of a chunk is padding of the linker, and the next word can be the
chunk.

1. After the start of an instance and before its init, the host writes the
   plan with c23_places_give of places_told.h. It is the value of C23_FAIL
   and a byte 0, then the value of C23_FAIL_PART and a byte 0. If that gives
   false, the host tells it. A place of the plan can be long, so room is 4096.
2. Before the memory of an instance goes, the host gives each chunk to
   c23_branches_keep or c23_counts_keep. The counts are atomic_int_least64_t,
   which has 8 bytes on each target. It gives the plan to c23_places_tell
   of places_told.h, since the module writes into the plan which places it
   reached. It does so also after a trap and at a reload.
3. The host checks each address and each size against the size of the memory.
   It stops to read the area at the first one that is outside.

===============================================================================
*/
#ifndef C23_BRANCHES_H
    #define C23_BRANCHES_H

    #include <assert.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>

    #include "system.h"

typedef struct {
    atomic_uchar *all;
    size_t size;
    bool is_tried;
} c23_branches_file_t;

static inline void c23_branches_map(c23_branches_file_t *file)
{
    const char *path = getenv("C23_BRANCHES");

    assert(file->is_tried || file->all == nullptr);
    if (file->is_tried || !path)
        return;
    file->is_tried = true;
    file->all = c23_system_map(path, &file->size);
}

[[nodiscard]] static inline atomic_uchar *c23_branches_keep(
    c23_branches_file_t *file, const unsigned char *bytes, size_t start,
    size_t count)
{
    c23_branches_map(file);
    if (!file->all || start > file->size || count > file->size - start)
        return (nullptr);
    for (size_t i = 0; i < count; i++)
        if (bytes[i])
            atomic_store_explicit(&file->all[start + i], 1,
                memory_order_relaxed);
    return (file->all + start);
}

[[nodiscard]] static inline atomic_uchar *c23_branches_keep_own(
    c23_branches_file_t *file, const unsigned char *bytes, size_t start,
    size_t count)
{
    atomic_uchar *all = c23_branches_keep(file, bytes, start, count);
    const char *path = getenv("C23_BRANCHES");

    assert(count > 0);
    if (!all && path)
        c23_system_stop("find the places of its branches in: ", path);
    return (all);
}

#endif
