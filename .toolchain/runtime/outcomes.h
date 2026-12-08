/*
** Copyright (C) 2026 Enkrid
**
** Under the GNU Affero General Public License, version 3 only: see license.
*/
#ifndef C23_OUTCOMES_H
    #define C23_OUTCOMES_H

    #include <stdatomic.h>
    #include <stddef.h>
    #include <stdlib.h>

    #ifdef _WIN32

int c23_outcomes_open(const char *path, int flags, ...) __asm__("_open");
long long c23_outcomes_get_length(int fd) __asm__("_filelengthi64");
long long c23_outcomes_get_handle(int fd) __asm__("_get_osfhandle");
int c23_outcomes_close(int fd) __asm__("_close");

static constexpr int C23_OUTCOMES_READ_WRITE = 0x8002;
static constexpr unsigned long C23_OUTCOMES_PAGE_READ_WRITE = 4ul;
static constexpr unsigned long C23_OUTCOMES_MAP_WRITE = 2ul;

void *c23_outcomes_create_mapping(void *file, void *security,
    unsigned long protect, unsigned long size_high, unsigned long size_low,
    const char *name) __asm__("CreateFileMappingA");
void *c23_outcomes_map_view(void *mapping, unsigned long access,
    unsigned long offset_high, unsigned long offset_low, size_t size)
    __asm__("MapViewOfFile");
    #else
        #include <fcntl.h>
        #include <sys/mman.h>
        #include <unistd.h>
    #endif

typedef struct {
    atomic_uchar *all;
    size_t size;
} c23_outcomes_file_t;

    #ifdef _WIN32

static inline atomic_uchar *c23_outcomes_map(const char *path,
    size_t *size)
{
    int fd = c23_outcomes_open(path, C23_OUTCOMES_READ_WRITE);
    long long length = fd < 0 ? 0 : c23_outcomes_get_length(fd);
    void *mapping = nullptr;

    if (length > 0)
        mapping = c23_outcomes_create_mapping(
            (void *)c23_outcomes_get_handle(fd), nullptr,
            C23_OUTCOMES_PAGE_READ_WRITE, 0ul, 0ul, nullptr);
    if (fd >= 0)
        c23_outcomes_close(fd);
    *size = length > 0 ? (size_t)length : 0;
    if (!mapping)
        return (nullptr);
    return ((atomic_uchar *)c23_outcomes_map_view(mapping,
        C23_OUTCOMES_MAP_WRITE, 0ul, 0ul, 0));
}

    #else

static inline atomic_uchar *c23_outcomes_map(const char *path,
    size_t *size)
{
    int fd = open(path, O_RDWR);
    off_t length = fd < 0 ? 0 : lseek(fd, 0, SEEK_END);
    void *all = MAP_FAILED;

    if (length > 0)
        all = mmap(nullptr, (size_t)length, PROT_READ | PROT_WRITE,
            MAP_SHARED, fd, 0);
    if (fd >= 0)
        close(fd);
    *size = length > 0 ? (size_t)length : 0;
    return (all == MAP_FAILED ? nullptr : (atomic_uchar *)all);
}

    #endif

static inline const c23_outcomes_file_t *c23_outcomes_get_file(void)
{
    static c23_outcomes_file_t file;
    static bool tried;
    const char *path = getenv("C23_BRANCHES");

    if (tried || !path)
        return (&file);
    tried = true;
    file.all = c23_outcomes_map(path, &file.size);
    if (!file.all)
        file.size = 0;
    return (&file);
}

static inline atomic_uchar *c23_outcomes_keep(
    const unsigned char *bytes, size_t start, size_t count)
{
    const c23_outcomes_file_t *file = c23_outcomes_get_file();

    if (!file->all || start > file->size || count > file->size - start)
        return (nullptr);
    for (size_t i = 0; i < count; i++)
        if (bytes[i])
            atomic_store_explicit(&file->all[start + i], 1,
                memory_order_relaxed);
    return (file->all + start);
}

#endif
