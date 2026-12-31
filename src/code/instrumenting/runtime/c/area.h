/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

area.h is the place where a host of wasm modules finds the results of a module.
branches.h tells what is in it, and what the host does.

c23_area_t             The addresses are pointers, so each one has 4 bytes in a
                       module.
c23b_plan              The host writes the plan of the case into it before any
                       code of the module runs. So no caller can give it.
C23B_BRANCHES          The host looks for this name.
C23_AREA_BRANCHES      The linker puts the chunks of all files together, and
                       gives their start and their end these names. Each kind
                       of chunk has 1 empty one, so the names always exist.

===============================================================================
*/
#ifndef C23_AREA_H
    #define C23_AREA_H

    #include <stdint.h>

static constexpr uint32_t C23_AREA_PLAN = 4096u;

typedef struct {
    uint32_t version;
    const unsigned char *branches;
    const unsigned char *branches_end;
    const unsigned char *counts;
    const unsigned char *counts_end;
    char *plan;
    uint32_t room;
} c23_area_t;

extern char c23b_plan[C23_AREA_PLAN];
extern const c23_area_t C23B_BRANCHES;

extern const unsigned char C23_AREA_BRANCHES[] __asm__("__start_c23b");
extern const unsigned char C23_AREA_BRANCHES_END[] __asm__("__stop_c23b");
extern const unsigned char C23_AREA_COUNTS[] __asm__("__start_c23l");
extern const unsigned char C23_AREA_COUNTS_END[] __asm__("__stop_c23l");

#endif
