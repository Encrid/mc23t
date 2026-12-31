// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Holder is where an object was taken.

	Place  Where it went into a constructor, if no line shows who frees it then.

===============================================================================
*/

namespace Toolchain;

public readonly record struct Holder( string Path, int Kind, string Place );
