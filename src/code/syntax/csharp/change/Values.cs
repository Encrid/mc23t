// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Values counts the conditions, and the values that the code asks if they are
	null.

	OpenKept  `a ??= b` has to change its place 1 time, and nothing runs 2 times.
	          So the copy keeps in a variable which side of `a` counts. It is
	          that of the value, until b runs. A `?.` before `a` would hide the
	          variable from b.
	IsKept    The value is `a`. It has to stay a place, so no call stands around
	          it. OpenTurn counts its other side before b runs, since b can end
	          with an error.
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
	private static bool IsKept( ExpressionSyntax node )
	{
		return node.Parent is AssignmentExpressionSyntax one && one.Left == node
			&& one.IsKind( SyntaxKind.CoalesceAssignmentExpression );
	}

	private static bool IsCounted( ExpressionSyntax node, Draft draft )
	{
		return node is not AnonymousFunctionExpressionSyntax && !IsKept( node ) && Hits.IsNumbered( node, draft );
	}

	private static ExpressionSyntax? FindKept( SyntaxNode? node, Draft draft )
	{
		return node is AssignmentExpressionSyntax one && IsKept( one.Left ) && Hits.IsNumbered( one.Left, draft )
			? one.Left : null;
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
		Debug.Assert( draft.IsBefore( node.Span.End ), "the walk goes forward" );
		draft.CopyTo( node.Span.End );
		if ( Places.IsCondition( node ) )
		{
			CloseCondition( node, draft );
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
		if ( FindKept( node, draft ) is not ExpressionSyntax place )
		{
			return;
		}
		Debug.Assert( draft.IsBefore( node.Span.End ), "the walk goes forward" );
		draft.CopyTo( node.SpanStart );
		if ( Calls.IsBound( place ) )
		{
			draft.Refuse( "copy a `??=` follows a `?.`, so no probe can stand there: divide the line", "" );
		}
		draft.Say( Hits.Probe + "Keep( " );
		Hits.SayNumber( place, 1, draft );
		draft.Say( " is var " );
		Hits.SayName( place, draft );
		draft.Say( ", " );
	}

	public static void OpenTurn( ExpressionSyntax node, Draft draft )
	{
		if ( FindKept( node.Parent, draft ) is ExpressionSyntax place && place != node )
		{
			Debug.Assert( place.Span.End < node.SpanStart, "the place stands before its value" );
			draft.SayAt( node.SpanStart, Hits.Probe + "Turn" );
			Trees.SayType( node, draft );
			draft.Say( "( " + Hits.Probe + "Hit( " );
			Hits.SayName( place, draft );
			draft.Say( " = " );
			Hits.SayNumber( place, 0, draft );
			draft.Say( " ), " );
		}
	}

	public static void CloseTurn( ExpressionSyntax node, Draft draft )
	{
		if ( FindKept( node.Parent, draft ) is ExpressionSyntax place && place != node )
		{
			draft.SayAt( node.Span.End, " )" );
		}
	}

	public static void CloseKept( ExpressionSyntax node, Draft draft )
	{
		if ( FindKept( node, draft ) is ExpressionSyntax place )
		{
			draft.SayAt( node.Span.End, ", " );
			Hits.SayName( place, draft );
			draft.Say( " )" );
		}
	}
}
