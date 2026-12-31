/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

area.c is the area of a module of a test build. Each module has 1.

===============================================================================
*/
#include "area.h"

char c23b_plan[C23_AREA_PLAN];

const c23_area_t C23B_BRANCHES = {
    .version = 1u,
    .branches = C23_AREA_BRANCHES,
    .branches_end = C23_AREA_BRANCHES_END,
    .counts = C23_AREA_COUNTS,
    .counts_end = C23_AREA_COUNTS_END,
    .plan = c23b_plan,
    .room = sizeof(c23b_plan),
};
