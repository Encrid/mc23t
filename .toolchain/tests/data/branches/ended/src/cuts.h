/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/
#pragma once

#ifdef TEST_BUILD
extern bool NO_ABORT;
#else
constexpr bool NO_ABORT = false;
#endif
