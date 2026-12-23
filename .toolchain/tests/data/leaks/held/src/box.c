/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <stdlib.h>

#include "box.h"

struct box {
    int size;
};

static int opened;

box_t *box_open(int size)
{
    box_t *box = malloc(sizeof(*box));

    if (box) {
        box->size = size;
        opened++;
    }
    return (box);
}

int box_close(box_t *box)
{
    if (box)
        opened--;
    free(box);
    return (opened);
}
