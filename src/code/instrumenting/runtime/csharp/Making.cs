// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Making is the row of 1 `new` that has not ended.

	Outer   The number of the `new` around it, or 0.
	Held    What went into the call of `base`.
	IsFull  A constructor calls `base` of .NET 1 time, so the row takes no more.

===============================================================================
*/

using System;

namespace Toolchain;

public readonly record struct Making( long Outer, Type Type )
{
	public object? Held { get; init; }
	public bool IsFull { get; init; }
}
