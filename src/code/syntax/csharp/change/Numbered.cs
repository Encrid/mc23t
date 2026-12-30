// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Numbered is a file, and the place of each of its branches.

===============================================================================
*/

using System.Collections.Generic;
using Microsoft.CodeAnalysis;

namespace Syntax;

public readonly record struct Numbered( Report Report, Dictionary<SyntaxNode, int> Numbers );
