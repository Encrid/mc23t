/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef SHARED_CORE_H
    #define SHARED_CORE_H

static inline int core_sign(int value)
{
    if (value < 0)
        return (-1);
    return (1);
}

int core_pick(int value);

#endif
