// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Owner is who frees an object after it went into a constructor.

	None    No line shows it.
	Code    The code that took the object.
	Outer   The object that the constructor makes.

===============================================================================
*/

namespace Syntax;

public enum Owner
{
	None,
	Code,
	Outer,
}
