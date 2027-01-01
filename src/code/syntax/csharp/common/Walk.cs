// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Walk gives each node under a place, in the order of the text. A second start
	uses the same table.

	Walk    It takes memory.
	isDeep  The walk also reads what stands between the code: a directive, and
	        the comment of a declaration.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using Microsoft.CodeAnalysis;

namespace Syntax;

public sealed class Walk( bool isDeep )
{
	private readonly Stack<SyntaxNode> _left = [];

	public void Start( SyntaxNode node )
	{
		_left.Clear();
		_left.Push( node );
	}

	public bool TryNext( [NotNullWhen( true )] out SyntaxNode? node )
	{
		if ( !_left.TryPop( out node ) )
		{
			return false;
		}
		foreach ( SyntaxNodeOrToken one in node.ChildNodesAndTokens().Reverse() )
		{
			if ( one.AsNode() is SyntaxNode child )
			{
				_left.Push( child );
			}
			PushToken( one.AsToken() );
		}
		return true;
	}

	private void PushToken( SyntaxToken token )
	{
		if ( isDeep && token.HasStructuredTrivia )
		{
			Push( token.LeadingTrivia );
			Push( token.TrailingTrivia );
		}
	}

	private void Push( SyntaxTriviaList list )
	{
		foreach ( SyntaxTrivia one in list )
		{
			if ( one.GetStructure() is SyntaxNode node )
			{
				_left.Push( node );
			}
		}
	}
}
