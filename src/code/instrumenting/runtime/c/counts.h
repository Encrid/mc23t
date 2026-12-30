/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

counts.h writes the counts of 1 file of the code into the file of the leaks of
a case. test --leaks puts it into the code, and a host of wasm modules calls it
for each chunk of counts.

C23_COUNTS_ROOM         The size of the line, for the length of the path and
                        the number of counts. A count has 20 characters at
                        most.
c23_counts_put_number   It gives the place after the number.
c23_counts_append       It gives false, and writes nothing, if C23_LEAKS is
                        not set. The line goes out with 1 write, so programs
                        that end at the same time do not mix their lines. An
                        append of Windows is a seek and a write. So there it
                        waits until no other program holds the file.
c23_counts_keep         The line is the path, then each count after a space.

===============================================================================
*/
#ifndef C23_COUNTS_H
    #define C23_COUNTS_H

    #include <assert.h>
    #include <fcntl.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>
    #include <string.h>

    #ifdef _WIN32
        #include <errno.h>
        #include <io.h>
        #include <share.h>
        #include <sys/stat.h>
    #else
        #include <unistd.h>
    #endif

    #define C23_COUNTS_ROOM(length, slots) ((length) + 2 + 22 * (slots))

[[nodiscard]] static inline size_t c23_counts_put_number(char *line, size_t at,
    int64_t n)
{
    char digits[24];
    uint64_t left = n < 0 ? 0ull - (uint64_t)n : (uint64_t)n;
    size_t count = 0;

    assert(line != nullptr);
    if (n < 0)
        line[at++] = '-';
    do {
        digits[count++] = (char)('0' + left % 10u);
        left /= 10u;
    } while (left);
    while (count)
        line[at++] = digits[--count];
    return (at);
}

    #ifdef _WIN32

[[nodiscard]] static inline bool c23_counts_append(const char *line,
    size_t length)
{
    const char *path = getenv("C23_LEAKS");
    int32_t fd = -1;
    bool written;

    assert(line != nullptr);
    if (!path)
        return (false);
    do
        fd = _sopen(path, _O_WRONLY | _O_CREAT | _O_APPEND | _O_BINARY,
            _SH_DENYRW, _S_IREAD | _S_IWRITE);
    while (fd < 0 && errno == EACCES);
    if (fd < 0)
        return (false);
    written = _write(fd, line, (uint32_t)length) == (int32_t)length;
    _close(fd);
    return (written);
}

    #else

[[nodiscard]] static inline bool c23_counts_append(const char *line,
    size_t length)
{
    const char *path = getenv("C23_LEAKS");
    int32_t fd = path ? open(path, O_WRONLY | O_CREAT | O_APPEND, 0644) : -1;
    bool written;

    if (fd < 0)
        return (false);
    written = write(fd, line, length) == (ssize_t)length;
    close(fd);
    return (written);
}

    #endif

[[nodiscard]] static inline bool c23_counts_keep(char *line, const char *path,
    const int64_t *counts, size_t slots)
{
    size_t at = strlen(path);

    memcpy(line, path, at);
    for (size_t i = 0; i < slots; i++) {
        line[at++] = ' ';
        at = c23_counts_put_number(line, at, counts[i]);
    }
    line[at++] = '\n';
    return (c23_counts_append(line, at));
}

#endif
