/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

system_posix.h is the part of system.h for a system with the calls of POSIX.

mtc_system_append           A program of C# locks the file, then it looks for
                            the end and writes there. So an append waits for
                            the same lock.

===============================================================================
*/
#ifndef MTC_SYSTEM_POSIX_H
    #define MTC_SYSTEM_POSIX_H

    #include <assert.h>
    #include <errno.h>
    #include <fcntl.h>
    #include <sched.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>
    #include <string.h>
    #include <sys/file.h>
    #include <sys/mman.h>
    #include <unistd.h>

static constexpr char MTC_SYSTEM_STOPPED[] =
    "my_toolchain stopped this program, since it cannot ";

[[noreturn]] static inline void mtc_system_stop(const char *text,
    const char *path)
{
    const char *texts[] = {MTC_SYSTEM_STOPPED, text, path, "\n"};
    size_t at = 0;

    assert(text != nullptr && path != nullptr);
    while (at < sizeof(texts) / sizeof(*texts)
        && write(STDERR_FILENO, texts[at], strlen(texts[at])) > 0)
        at++;
    abort();
}

[[nodiscard]] static inline atomic_uchar *mtc_system_map(const char *path,
    size_t *size)
{
    int32_t fd = open(path, O_RDWR);
    off_t length = fd < 0 ? -1 : lseek(fd, 0, SEEK_END);
    void *all = MAP_FAILED;

    assert(size != nullptr);
    if (length > 0)
        all = mmap(nullptr, (size_t)length, PROT_READ | PROT_WRITE,
            MAP_SHARED, fd, 0);
    if (length < 0 || close(fd) != 0 || (length > 0 && all == MAP_FAILED))
        mtc_system_stop("map its results: ", path);
    *size = (size_t)length;
    return (length > 0 ? (atomic_uchar *)all : nullptr);
}

[[nodiscard]] static inline bool mtc_system_append(const char *path,
    const char *line, size_t length)
{
    int32_t fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0644);
    int32_t held = -1;
    bool written;

    assert(line != nullptr);
    if (fd < 0)
        return (false);
    do
        held = flock(fd, LOCK_EX);
    while (held != 0 && errno == EINTR);
    written = held == 0 && write(fd, line, length) == (ssize_t)length;
    return (close(fd) == 0 && written);
}

static inline void mtc_system_give_turn(void)
{
    if (sched_yield() != 0)
        abort();
}

#endif
