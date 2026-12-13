/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef POINTED_H
    #define POINTED_H

typedef int (*take_value_t)(int base);

extern take_value_t take_value;

#endif
