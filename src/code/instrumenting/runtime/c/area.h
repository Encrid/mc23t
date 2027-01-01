/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

area.h is the place where a host of wasm modules finds the results of a module.
branches.h tells what is in it, and what the host does.

mtc_area_t             The addresses are pointers, so each one has 4 bytes in a
                       module.
mtc_plan               The host writes the plan of the case into it before any
                       code of the module runs. So no caller can give it.
MTC_AREA               The host looks for this name.
MTC_AREA_BRANCHES      The linker puts the chunks of all files together, and
                       gives their start and their end these names. Each kind
                       of chunk has 1 empty one, so the names always exist.

===============================================================================
*/
#ifndef MTC_AREA_H
    #define MTC_AREA_H

    #include <stdint.h>

static constexpr uint32_t MTC_AREA_PLAN = 4096u;

typedef struct {
    uint32_t version;
    const unsigned char *branches;
    const unsigned char *branches_end;
    const unsigned char *counts;
    const unsigned char *counts_end;
    char *plan;
    uint32_t room;
} mtc_area_t;

extern char mtc_plan[MTC_AREA_PLAN];
extern const mtc_area_t MTC_AREA;

extern const unsigned char MTC_AREA_BRANCHES[] __asm__("__start_mtcb");
extern const unsigned char MTC_AREA_BRANCHES_END[] __asm__("__stop_mtcb");
extern const unsigned char MTC_AREA_COUNTS[] __asm__("__start_mtcl");
extern const unsigned char MTC_AREA_COUNTS_END[] __asm__("__stop_mtcl");

#endif
