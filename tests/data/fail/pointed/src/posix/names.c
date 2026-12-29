/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#include <dlfcn.h>

#include "pointed.h"

int name_known(void)
{
    return (dlsym(RTLD_DEFAULT, "take_value") != nullptr);
}
