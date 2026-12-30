// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Copier walks through a file, and gives each node to Marks.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public sealed class Copier( Numbered file ) : CSharpSyntaxRewriter
{
	public override SyntaxNode? Visit( SyntaxNode? node )
	{
		return Marks.Change( node, base.Visit( node ), file );
	}
}
