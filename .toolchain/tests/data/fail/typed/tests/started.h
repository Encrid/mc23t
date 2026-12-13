/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#ifndef STARTED_H
    #define STARTED_H
    #pragma clang system_header

typedef unsigned long (__attribute__((stdcall)) *start_fn_t)(void *arg);

int start_one(start_fn_t start, void *arg);
int start_two(void *_Nullable (*_Nonnull start)(void *_Nullable arg),
    void *_Nullable arg);

#endif
