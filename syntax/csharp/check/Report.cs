// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Report keeps the faults of a file.

===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;

namespace Syntax;

public sealed class Report( SemanticModel model, Request request, Answer answer )
{
	public SemanticModel Model => model;
	public Request Request => request;
	public Answer Answer => answer;

	public bool IsIn( string folder )
	{
		return folder.Length > 0
			&& model.SyntaxTree.FilePath.StartsWith( folder + "/", StringComparison.Ordinal );
	}

	public int GetLine( SyntaxNodeOrToken node )
	{
		return model.SyntaxTree.GetLineSpan( node.Span ).StartLinePosition.Line + 1;
	}

	public void Add( string rule, SyntaxNodeOrToken node, string what )
	{
		answer.Faults.Add( new Fault( model.SyntaxTree.FilePath, GetLine( node ) ) { Rule = rule, What = what } );
	}
}
