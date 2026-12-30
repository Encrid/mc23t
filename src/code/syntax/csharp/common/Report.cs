// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Report is a file with the request and its answer. It keeps the faults.

===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;

namespace Syntax;

public readonly record struct Report( SemanticModel Model, Request Request, Answer Answer )
{
	public bool IsIn( string folder )
	{
		return folder.Length > 0
			&& Model.SyntaxTree.FilePath.StartsWith( folder + "/", StringComparison.Ordinal );
	}

	public int GetLine( SyntaxNodeOrToken node )
	{
		return Model.SyntaxTree.GetLineSpan( node.Span ).StartLinePosition.Line + 1;
	}

	public void Add( string rule, SyntaxNodeOrToken node, string what )
	{
		Answer.Faults.Add( new Fault( Model.SyntaxTree.FilePath, GetLine( node ) ) { Rule = rule, What = what } );
	}
}
