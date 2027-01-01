/*
** SPDX-FileCopyrightText: 2026 Enkrid
**
** SPDX-License-Identifier: AGPL-3.0-only
*/

/*
===============================================================================

places_wasm.h has the functions of places_hold.h and places_told.h for a wasm
module. A module has no second thread, so nothing can wait there. It has no
file, so the host tells what happened at the places. Then a row with a hold
tells no line, and the case fails.

===============================================================================
*/
#ifndef MTC_PLACES_WASM_H
    #define MTC_PLACES_WASM_H

    #include <stdint.h>

static inline void mtc_places_tell([[maybe_unused]] char *plan)
{
}

[[nodiscard]] static inline int64_t mtc_places_get_times(
    [[maybe_unused]] char *plan, [[maybe_unused]] const char *place)
{
    return (0);
}

[[nodiscard]] static inline bool mtc_places_is_until(
    [[maybe_unused]] char *plan, [[maybe_unused]] const char *call)
{
    return (false);
}

static inline void mtc_system_give_turn(void)
{
}

#endif
