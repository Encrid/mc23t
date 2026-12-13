/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef POOL_H
    #define POOL_H

void *pool_take(void);
void *wrapped_take(void);
int plain(int number);

#endif
