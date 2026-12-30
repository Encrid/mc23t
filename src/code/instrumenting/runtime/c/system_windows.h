/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

system_windows.h is the part of system.h for Windows. Its calls have names of
their own here, so that windows.h and io.h bring no name into a changed copy.

C23_SYSTEM_READ_WRITE       _O_RDWR and _O_BINARY.
C23_SYSTEM_ADD              _O_WRONLY, _O_CREAT, _O_APPEND and _O_BINARY.
C23_SYSTEM_ALONE            _SH_DENYRW.
C23_SYSTEM_OWN              _S_IREAD and _S_IWRITE.
C23_SYSTEM_HELD             EACCES.
c23_system_append           An append of Windows is a seek and a write. So it
                            waits until no other program holds the file.

===============================================================================
*/
#ifndef C23_SYSTEM_WINDOWS_H
    #define C23_SYSTEM_WINDOWS_H

    #include <assert.h>
    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdint.h>

static constexpr int32_t C23_SYSTEM_READ_WRITE = 0x8002;
static constexpr uint32_t C23_SYSTEM_PAGE_READ_WRITE = 4u;
static constexpr uint32_t C23_SYSTEM_MAP_WRITE = 2u;
static constexpr int32_t C23_SYSTEM_ADD = 0x8109;
static constexpr int32_t C23_SYSTEM_ALONE = 0x10;
static constexpr int32_t C23_SYSTEM_OWN = 0x180;
static constexpr int32_t C23_SYSTEM_HELD = 13;

int32_t c23_system_open(const char *path, int32_t flags, ...)
    __asm__("_open");
int32_t c23_system_open_shared(const char *path, int32_t flags,
    int32_t shared, ...) __asm__("_sopen");
int32_t c23_system_write(int32_t fd, const void *bytes, uint32_t length)
    __asm__("_write");
int32_t c23_system_close(int32_t fd) __asm__("_close");
int32_t *c23_system_get_error(void) __asm__("_errno");
int64_t c23_system_get_length(int32_t fd) __asm__("_filelengthi64");
int64_t c23_system_get_handle(int32_t fd) __asm__("_get_osfhandle");
int32_t c23_system_switch(void) __asm__("SwitchToThread");

void *c23_system_create_mapping(void *file, void *security, uint32_t protect,
    uint32_t size_high, uint32_t size_low, const char *name)
    __asm__("CreateFileMappingA");
void *c23_system_map_view(void *mapping, uint32_t access,
    uint32_t offset_high, uint32_t offset_low, size_t size)
    __asm__("MapViewOfFile");

[[nodiscard]] static inline atomic_uchar *c23_system_map(const char *path,
    size_t *size)
{
    int32_t fd = c23_system_open(path, C23_SYSTEM_READ_WRITE);
    int64_t length = fd < 0 ? 0 : c23_system_get_length(fd);
    void *mapping = nullptr;

    assert(size != nullptr);
    if (length > 0)
        mapping = c23_system_create_mapping(
            (void *)c23_system_get_handle(fd), nullptr,
            C23_SYSTEM_PAGE_READ_WRITE, 0u, 0u, nullptr);
    if (fd >= 0)
        (void)c23_system_close(fd);
    *size = length > 0 ? (size_t)length : 0;
    if (!mapping)
        return (nullptr);
    return ((atomic_uchar *)c23_system_map_view(mapping,
        C23_SYSTEM_MAP_WRITE, 0u, 0u, 0));
}

[[nodiscard]] static inline bool c23_system_append(const char *path,
    const char *line, size_t length)
{
    int32_t fd = -1;
    bool written;

    assert(line != nullptr);
    do
        fd = c23_system_open_shared(path, C23_SYSTEM_ADD, C23_SYSTEM_ALONE,
            C23_SYSTEM_OWN);
    while (fd < 0 && *c23_system_get_error() == C23_SYSTEM_HELD);
    if (fd < 0)
        return (false);
    written = c23_system_write(fd, line, (uint32_t)length) == (int32_t)length;
    (void)c23_system_close(fd);
    return (written);
}

static inline void c23_system_give_turn(void)
{
    (void)c23_system_switch();
}

#endif
