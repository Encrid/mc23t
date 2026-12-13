/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef BOX_H
    #define BOX_H

typedef struct box box_t;

box_t *box_open(int size);
int box_close(box_t *box);
int box_count(void);
int box_number(int base, box_t *box);
[[gnu::format(printf, 1, 2)]] char *box_format(const char *text, ...);

#endif
