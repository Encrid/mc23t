// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	BlockEnd says what becomes of a new block of memory.

	Brief  The block goes before the function ends.
	Made   The block belongs to a new object, or the caller gets it.
	Late   The block goes to an object that is older than the call.

===============================================================================
*/

namespace Syntax;

public enum BlockEnd
{
	Brief,
	Made,
	Late,
}
