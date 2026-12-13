/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef THINGS_H
    #define THINGS_H

typedef void *(*open_thing_t)(int size);
typedef void (*close_thing_t)(void *thing);

extern open_thing_t open_thing;
extern close_thing_t close_thing;

#endif
