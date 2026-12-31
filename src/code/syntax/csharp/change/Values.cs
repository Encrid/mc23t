// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Values counts the conditions, and the values that the code asks if they are
	null.

	GetAsked  The value that the report names.
	OpenKept  `a ??= b` has to change its place 1 time, and nothing runs 2 times.
	          So the copy keeps in a variable which place counts. It is that of
	          the value, until b runs.
	Close     No call can go around a value that follows a `?.`. So the probe
	          stands behind it.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Values
{
	public static SyntaxNode GetAsked( SyntaxNode node )
	{
		return node is ExpressionSyntax one && IsKept( one ) ? ((AssignmentExpressionSyntax)node.Parent!).Left : node;
	}

	private static bool IsKept( ExpressionSyntax node )
	{
		return node.Parent is AssignmentExpressionSyntax one && one.Right == node
			&& one.IsKind( SyntaxKind.CoalesceAssignmentExpression );
	}

	private static bool IsCounted( ExpressionSyntax node, Draft draft )
	{
		return node is not AnonymousFunctionExpressionSyntax && Hits.IsNumbered( node, draft );
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		if ( Calls.IsBound( node ) || !IsCounted( node, draft ) )
		{
			return;
		}
		Debug.Assert( draft.IsBefore( node.Span.End ), "the walk goes forward" );
		if ( Places.IsCondition( node ) )
		{
			draft.SayAt( node.SpanStart, "(((" );
		}
		else if ( IsKept( node ) )
		{
			draft.SayAt( node.SpanStart, "((" );
			Hits.SayName( node, draft );
			draft.Say( " = " );
			Hits.SayNumber( node, 0, draft );
			draft.Say( ") >= 0 ? " );
		}
		else
		{
			draft.CopyTo( node.SpanStart );
			Hits.SayPlace( Hits.Probe + "See", node, draft );
			draft.Say( ", " );
		}
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		if ( !IsCounted( node, draft ) )
		{
			return;
		}
		Debug.Assert( !IsKept( node ) || !Calls.IsBound( node ), "a value after `??=` begins on its own" );
		draft.CopyTo( node.Span.End );
		if ( Places.IsCondition( node ) )
		{
			CloseCondition( node, draft );
		}
		else if ( IsKept( node ) )
		{
			draft.Say( " : default!)" );
		}
		else if ( Calls.IsBound( node ) )
		{
			Hits.SayPlace( ".SeeInChain", node, draft );
			draft.Say( " )" );
		}
		else
		{
			draft.Say( " )" );
		}
	}

	private static void CloseCondition( ExpressionSyntax node, Draft draft )
	{
		draft.Say( ") && (" );
		Hits.SayCall( node, draft );
		draft.Say( " || true)) || (" );
		Hits.SayPlace( Hits.Probe + "Hit", node, draft );
		draft.Say( " ) && false))" );
	}

	public static void OpenKept( ExpressionSyntax node, Draft draft )
	{
		if ( node is AssignmentExpressionSyntax one && IsKept( one.Right ) && Hits.IsNumbered( one.Right, draft ) )
		{
			draft.CopyTo( node.SpanStart );
			draft.Say( Hits.Probe + "Keep( " );
			Hits.SayNumber( one.Right, 1, draft );
			draft.Say( " is var " );
			Hits.SayName( one.Right, draft );
			draft.Say( ", " );
		}
	}

	public static void CloseKept( ExpressionSyntax node, Draft draft )
	{
		if ( node is AssignmentExpressionSyntax one && IsKept( one.Right ) && Hits.IsNumbered( one.Right, draft ) )
		{
			draft.SayAt( node.Span.End, ", " );
			Hits.SayName( one.Right, draft );
			draft.Say( " )" );
		}
	}
}
