// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Report is 1 file that is read, and the place for what is found in it.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.Text;

namespace Syntax;

public readonly record struct Report( SemanticModel Model, Job Job )
{
	public Request Request => Job.Request;
	public Answer Answer => Job.Answer;
	public string Path => Model.SyntaxTree.FilePath;

	public int GetLine( SyntaxNodeOrToken node )
	{
		return Model.SyntaxTree.GetLineSpan( node.Span ).StartLinePosition.Line + 1;
	}

	public void AddAt( string what, TextSpan place )
	{
		int line = Model.SyntaxTree.GetLineSpan( place ).StartLinePosition.Line + 1;

		Answer.Faults.Add( new Fault( Path, what, line ) );
	}

	public void Add( string what, SyntaxNodeOrToken node )
	{
		Answer.Faults.Add( new Fault( Path, what, GetLine( node ) ) );
	}

	public void Add( string what, SyntaxNodeOrToken node, string name )
	{
		Answer.Faults.Add( new Fault( Path, what, GetLine( node ) ) { Name = name } );
	}

	public void Add( string what, SyntaxNodeOrToken node, int count )
	{
		Answer.Faults.Add( new Fault( Path, what, GetLine( node ) ) { Count = count } );
	}
}
