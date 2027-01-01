/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

system_windows.h is the part of system.h for Windows. Its calls have names of
their own here, so that windows.h and io.h bring no name into a changed copy.

MTC_SYSTEM_ERRORS           The number of stderr.
MTC_SYSTEM_READ_WRITE       _O_RDWR and _O_BINARY.
MTC_SYSTEM_ADD              _O_WRONLY, _O_CREAT, _O_APPEND and _O_BINARY.
MTC_SYSTEM_ALONE            _SH_DENYRW.
MTC_SYSTEM_OWN              _S_IREAD and _S_IWRITE.
MTC_SYSTEM_HELD             EACCES.
MTC_SYSTEM_TURNS            How often the open of the results tries again. It
                            lets others read and write the file. But a scanner
                            of viruses can hold a new file for some time.
MTC_SYSTEM_TURN             The milliseconds before it tries again.
mtc_system_append           An append of Windows is a seek and a write. So it
                            waits until no other program holds the file.

===============================================================================
*/
#ifndef MTC_SYSTEM_WINDOWS_H
    #define MTC_SYSTEM_WINDOWS_H

    #include <assert.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>
    #include <stdlib.h>
    #include <string.h>

static constexpr int32_t MTC_SYSTEM_ERRORS = 2;
static constexpr int32_t MTC_SYSTEM_READ_WRITE = 0x8002;
static constexpr uint32_t MTC_SYSTEM_PAGE_READ_WRITE = 4u;
static constexpr uint32_t MTC_SYSTEM_MAP_WRITE = 2u;
static constexpr int32_t MTC_SYSTEM_ADD = 0x8109;
static constexpr int32_t MTC_SYSTEM_ALONE = 0x10;
static constexpr int32_t MTC_SYSTEM_OWN = 0x180;
static constexpr int32_t MTC_SYSTEM_HELD = 13;
static constexpr int32_t MTC_SYSTEM_TURNS = 100;
static constexpr uint32_t MTC_SYSTEM_TURN = 20u;
static constexpr char MTC_SYSTEM_STOPPED[] =
    "my_toolchain stopped this program, since it cannot ";

int32_t mtc_system_open(const char *path, int32_t flags, ...)
    __asm__("_open");
int32_t mtc_system_open_shared(const char *path, int32_t flags,
    int32_t shared, ...) __asm__("_sopen");
int32_t mtc_system_write(int32_t fd, const void *bytes, uint32_t length)
    __asm__("_write");
int32_t mtc_system_close(int32_t fd) __asm__("_close");
int32_t *mtc_system_get_error(void) __asm__("_errno");
int64_t mtc_system_get_length(int32_t fd) __asm__("_filelengthi64");
int64_t mtc_system_get_handle(int32_t fd) __asm__("_get_osfhandle");
void mtc_system_sleep(uint32_t milliseconds) __asm__("Sleep");

void *mtc_system_create_mapping(void *file, void *security, uint32_t protect,
    uint32_t size_high, uint32_t size_low, const char *name)
    __asm__("CreateFileMappingA");
void *mtc_system_map_view(void *mapping, uint32_t access,
    uint32_t offset_high, uint32_t offset_low, size_t size)
    __asm__("MapViewOfFile");

[[noreturn]] static inline void mtc_system_stop(const char *text,
    const char *path)
{
    const char *texts[] = {MTC_SYSTEM_STOPPED, text, path, "\n"};
    size_t at = 0;

    assert(text != nullptr && path != nullptr);
    while (at < sizeof(texts) / sizeof(*texts)
        && mtc_system_write(MTC_SYSTEM_ERRORS, texts[at],
            (uint32_t)strlen(texts[at])) > 0)
        at++;
    abort();
}

[[nodiscard]] static inline int32_t mtc_system_open_results(const char *path)
{
    int32_t fd = mtc_system_open(path, MTC_SYSTEM_READ_WRITE);

    for (int32_t i = 0; i < MTC_SYSTEM_TURNS && fd < 0
        && *mtc_system_get_error() == MTC_SYSTEM_HELD; i++) {
        mtc_system_sleep(MTC_SYSTEM_TURN);
        fd = mtc_system_open(path, MTC_SYSTEM_READ_WRITE);
    }
    return (fd);
}

[[nodiscard]] static inline atomic_uchar *mtc_system_map(const char *path,
    size_t *size)
{
    int32_t fd = mtc_system_open_results(path);
    int64_t length = fd < 0 ? -1 : mtc_system_get_length(fd);
    void *mapping = nullptr;
    void *all = nullptr;

    assert(size != nullptr);
    if (length > 0)
        mapping = mtc_system_create_mapping(
            (void *)mtc_system_get_handle(fd), nullptr,
            MTC_SYSTEM_PAGE_READ_WRITE, 0u, 0u, nullptr);
    if (mapping)
        all = mtc_system_map_view(mapping, MTC_SYSTEM_MAP_WRITE, 0u, 0u, 0);
    if (length < 0 || mtc_system_close(fd) != 0 || (length > 0 && !all))
        mtc_system_stop("map its results: ", path);
    *size = (size_t)length;
    return ((atomic_uchar *)all);
}

[[nodiscard]] static inline bool mtc_system_append(const char *path,
    const char *line, size_t length)
{
    int32_t fd = -1;
    bool written;

    assert(line != nullptr);
    do
        fd = mtc_system_open_shared(path, MTC_SYSTEM_ADD, MTC_SYSTEM_ALONE,
            MTC_SYSTEM_OWN);
    while (fd < 0 && *mtc_system_get_error() == MTC_SYSTEM_HELD);
    if (fd < 0)
        return (false);
    written = mtc_system_write(fd, line, (uint32_t)length) == (int32_t)length;
    return (mtc_system_close(fd) == 0 && written);
}

static inline void mtc_system_give_turn(void)
{
    mtc_system_sleep(0);
}

#endif
