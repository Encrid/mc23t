// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Copier goes through each part of a file. Marks changes what a test counts.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public sealed class Copier( Draft draft ) : CSharpSyntaxWalker
{
	public override void Visit( SyntaxNode? node )
	{
		Marks.Open( node, draft );
		base.Visit( node );
		Marks.Close( node, draft );
	}
}
