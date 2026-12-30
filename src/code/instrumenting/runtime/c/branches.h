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

The calls of Windows have names of their own here, so that windows.h and io.h
bring no name into a file with probes.

C23_BRANCHES_READ_WRITE       _O_RDWR and _O_BINARY.
c23_branches_file_t           Each file with probes has its own mapping.
c23_branches_get_file         It maps the file once, and tries no second time.
c23_branches_keep             It sets a byte of the file, from start on, for
                              each byte that is not 0. If the range passes the
                              end of the file, it gives nullptr. So a host can
                              give it the bytes of a module it does not trust.

What a host of wasm modules does:

A wasm module has no file and no environment. So a module of a test build keeps
its results in an area of its memory. The constant global c23b_branches is the
address of the area in the exported memory. The host runs no code of the module
to read it. A module of a normal build has no such global.

The area is 7 words of 4 bytes, the low byte first:

    version         1. For another version the host does nothing.
    branches        The first chunk of branches, or 0.
    branches_end    The end of the last one, or 0.
    counts          The first chunk of counts, or 0.
    counts_end      The end of the last one, or 0.
    plan            The place for the calls that must fail.
    room            Its size in bytes.

A chunk of branches starts at a multiple of 4. It is the word bits, the word
start, then as many bytes as bits tells. A chunk of counts starts at a multiple
of 8. It is the word slots, the word length, then as many signed integers of 8
bytes as slots tells. The path of length bytes and a byte 0 follow. A word 0 in
the place of a chunk is padding of the linker, and the next word can be the
chunk.

1. After the start of an instance and before its init, the host writes the
   plan. It is the value of C23_FAIL and a byte 0, then the value of
   C23_FAIL_PART and a byte 0. If they are larger than room, the host writes
   nothing and tells it.
2. Before the memory of an instance goes, the host gives each chunk to
   c23_branches_keep or c23_counts_keep. It does so also after a trap and at a
   reload.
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

    #ifndef _WIN32
        #include <fcntl.h>
        #include <sys/mman.h>
        #include <unistd.h>
    #endif

    #ifdef _WIN32

int32_t c23_branches_open(const char *path, int32_t flags, ...)
    __asm__("_open");
int64_t c23_branches_get_length(int32_t fd) __asm__("_filelengthi64");
int64_t c23_branches_get_handle(int32_t fd) __asm__("_get_osfhandle");
int32_t c23_branches_close(int32_t fd) __asm__("_close");

static constexpr int32_t C23_BRANCHES_READ_WRITE = 0x8002;
static constexpr uint32_t C23_BRANCHES_PAGE_READ_WRITE = 4u;
static constexpr uint32_t C23_BRANCHES_MAP_WRITE = 2u;

void *c23_branches_create_mapping(void *file, void *security,
    uint32_t protect, uint32_t size_high, uint32_t size_low,
    const char *name) __asm__("CreateFileMappingA");
void *c23_branches_map_view(void *mapping, uint32_t access,
    uint32_t offset_high, uint32_t offset_low, size_t size)
    __asm__("MapViewOfFile");
    #endif

typedef struct {
    atomic_uchar *all;
    size_t size;
} c23_branches_file_t;

    #ifdef _WIN32

[[nodiscard]] static inline atomic_uchar *c23_branches_map(const char *path,
    size_t *size)
{
    int32_t fd = c23_branches_open(path, C23_BRANCHES_READ_WRITE);
    int64_t length = fd < 0 ? 0 : c23_branches_get_length(fd);
    void *mapping = nullptr;

    assert(size != nullptr);
    if (length > 0)
        mapping = c23_branches_create_mapping(
            (void *)c23_branches_get_handle(fd), nullptr,
            C23_BRANCHES_PAGE_READ_WRITE, 0u, 0u, nullptr);
    if (fd >= 0)
        (void)c23_branches_close(fd);
    *size = length > 0 ? (size_t)length : 0;
    if (!mapping)
        return (nullptr);
    return ((atomic_uchar *)c23_branches_map_view(mapping,
        C23_BRANCHES_MAP_WRITE, 0u, 0u, 0));
}

    #else

[[nodiscard]] static inline atomic_uchar *c23_branches_map(const char *path,
    size_t *size)
{
    int32_t fd = open(path, O_RDWR);
    off_t length = fd < 0 ? 0 : lseek(fd, 0, SEEK_END);
    void *all = MAP_FAILED;

    assert(size != nullptr);
    if (length > 0)
        all = mmap(nullptr, (size_t)length, PROT_READ | PROT_WRITE,
            MAP_SHARED, fd, 0);
    if (fd >= 0)
        close(fd);
    *size = length > 0 ? (size_t)length : 0;
    return (all == MAP_FAILED ? nullptr : (atomic_uchar *)all);
}

    #endif

[[nodiscard]]
static inline const c23_branches_file_t *c23_branches_get_file(void)
{
    static c23_branches_file_t file;
    static bool tried;
    const char *path = getenv("C23_BRANCHES");

    assert(tried || file.all == nullptr);
    if (tried || !path)
        return (&file);
    tried = true;
    file.all = c23_branches_map(path, &file.size);
    if (!file.all)
        file.size = 0;
    return (&file);
}

[[nodiscard]] static inline atomic_uchar *c23_branches_keep(
    const unsigned char *bytes, size_t start, size_t count)
{
    const c23_branches_file_t *file = c23_branches_get_file();

    if (!file->all || start > file->size || count > file->size - start)
        return (nullptr);
    for (size_t i = 0; i < count; i++)
        if (bytes[i])
            atomic_store_explicit(&file->all[start + i], 1,
                memory_order_relaxed);
    return (file->all + start);
}

#endif
