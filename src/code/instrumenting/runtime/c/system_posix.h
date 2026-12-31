/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

system_posix.h is the part of system.h for a system with the calls of POSIX.

===============================================================================
*/
#ifndef C23_SYSTEM_POSIX_H
    #define C23_SYSTEM_POSIX_H

    #include <assert.h>
    #include <fcntl.h>
    #include <sched.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>
    #include <sys/mman.h>
    #include <unistd.h>

[[nodiscard]] static inline atomic_uchar *c23_system_map(const char *path,
    size_t *size)
{
    int32_t fd = open(path, O_RDWR);
    off_t length = fd < 0 ? 0 : lseek(fd, 0, SEEK_END);
    void *all = MAP_FAILED;

    assert(size != nullptr);
    if (length > 0)
        all = mmap(nullptr, (size_t)length, PROT_READ | PROT_WRITE,
            MAP_SHARED, fd, 0);
    if (fd >= 0 && close(fd) != 0)
        all = MAP_FAILED;
    *size = length > 0 ? (size_t)length : 0;
    return (all == MAP_FAILED ? nullptr : (atomic_uchar *)all);
}

[[nodiscard]] static inline bool c23_system_append(const char *path,
    const char *line, size_t length)
{
    int32_t fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    bool written;

    if (fd < 0)
        return (false);
    written = write(fd, line, length) == (ssize_t)length;
    return (close(fd) == 0 && written);
}

static inline void c23_system_give_turn(void)
{
    if (sched_yield() != 0)
        abort();
}

#endif
