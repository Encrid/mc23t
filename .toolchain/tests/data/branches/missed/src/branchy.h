/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef BRANCHY_H
    #define BRANCHY_H

static inline int get_sign(int value)
{
    if (value < 0)
        return (-1);
    return (value > 0 ? 1 : 0);
}

int count_unused(int value);

#endif
