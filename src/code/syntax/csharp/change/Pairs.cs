// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Pairs counts the functions of [leaks] pairs, and the functions of an event.

	A function that takes counts its result, and one that gives back counts its
	first argument. A value that is zero or null counts nothing, since a call
	that failed took nothing.

	Open      The value is a part of a line. So it can stand in each place. A
	          function with no such value has to be a line.
	OpenLine  A function with no such value counts as a line.
	GetStep   What the line adds to the count of its kind.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Pairs
{
	private static (string Kind, int Step) GetPair( string name, Draft draft )
	{
		foreach ( KeyValuePair<string, string> pair in draft.Request.Pairs )
		{
			if ( draft.Request.Kinds.Count > 0 && (pair.Key == name || pair.Value == name) )
			{
				return (pair.Key, pair.Key == name ? 1 : -1);
			}
		}
		return ("", 0);
	}

	private static ExpressionSyntax GetCall( ExpressionSyntax node )
	{
		ExpressionSyntax call = node is AwaitExpressionSyntax one ? one.Expression : node;

		return call is ConditionalAccessExpressionSyntax { WhenNotNull: InvocationExpressionSyntax inner } ? inner
			: call;
	}

	private static ExpressionSyntax? GetValue( ExpressionSyntax node, int step, Draft draft )
	{
		return GetCall( node ) is not InvocationExpressionSyntax one ? null
			: step > 0 ? Calls.IsVoid( draft.Model, one ) ? null : one
			: one.ArgumentList.Arguments is [{ RefKindKeyword.RawKind: 0 } first, ..] ? first.Expression : null;
	}

	private static (string Kind, int Step) GetStepOf( ExpressionSyntax node, Draft draft )
	{
		(string Kind, int Step) own = GetPair( Calls.GetName( node ), draft );

		Debug.Assert( own.Step is >= -1 and <= 1, "1 call takes 1 resource" );
		if ( node is LiteralExpressionSyntax { Token.Value: null } )
		{
			return ("", 0);
		}
		if ( own.Step > 0 && GetValue( node, own.Step, draft ) == node )
		{
			return own;
		}
		if ( node.Parent is ArgumentSyntax { Parent.Parent: InvocationExpressionSyntax call } )
		{
			(string Kind, int Step) outer = GetPair( Calls.GetName( call ), draft );

			return outer.Step < 0 && GetValue( call, outer.Step, draft ) == node ? outer : ("", 0);
		}
		return ("", 0);
	}

	private static bool IsLost( ExpressionSyntax node, Draft draft )
	{
		int step = node is InvocationExpressionSyntax ? GetPair( Calls.GetName( node ), draft ).Step : 0;

		return step != 0 && GetValue( node, step, draft ) is null
			&& !(node.FirstAncestorOrSelf<ExpressionStatementSyntax>() is ExpressionStatementSyntax line
				&& GetCall( line.Expression ) == node);
	}

	private static void SayKind( string kind, Draft draft )
	{
		Debug.Assert( draft.Request.Kinds.Contains( kind ), kind );
		draft.Say( "( \"" );
		draft.Say( draft.Path );
		draft.Say( "\", " );
		draft.Say( draft.Request.Kinds.IndexOf( kind ) );
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		(string kind, int step) = GetStepOf( node, draft );

		Debug.Assert( step == 0 || kind.Length > 0, "a step has a kind" );
		if ( IsLost( node, draft ) )
		{
			draft.CopyTo( node.SpanStart );
			draft.Refuse( "copy the call of '{name}' gives no value to count, and is no line of its own",
				Calls.GetName( node ) );
		}
		if ( step != 0 && !Calls.IsBound( node ) )
		{
			draft.SayAt( node.SpanStart, Hits.Probe );
			draft.Say( step > 0 ? "Gain" : "Lose" );
			SayKind( kind, draft );
			draft.Say( ", " );
		}
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		(string kind, int step) = GetStepOf( node, draft );

		if ( step == 0 )
		{
			return;
		}
		Debug.Assert( kind.Length > 0, "a step has a kind" );
		draft.CopyTo( node.Span.End );
		if ( Calls.IsBound( node ) )
		{
			draft.Say( step > 0 ? ".GainInChain" : ".LoseInChain" );
			SayKind( kind, draft );
		}
		draft.Say( " )" );
	}

	private static (string Kind, int Step) GetStep( ExpressionStatementSyntax node, Draft draft )
	{
		if ( draft.Request.Kinds.Count == 0 )
		{
			return ("", 0);
		}
		if ( node.Expression is AssignmentExpressionSyntax one
			&& draft.Model.GetSymbolInfo( one.Left ).Symbol is IEventSymbol )
		{
			return ("event", one.IsKind( SyntaxKind.AddAssignmentExpression ) ? 1 : -1);
		}
		(string Kind, int Step) pair = GetPair( Calls.GetName( node.Expression ), draft );

		return pair.Step != 0 && GetValue( node.Expression, pair.Step, draft ) is not null ? ("", 0) : pair;
	}

	public static void OpenLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( GetStep( node, draft ).Step != 0 )
		{
			draft.SayAt( node.SpanStart, "{ " );
		}
	}

	public static void CloseLine( ExpressionStatementSyntax node, Draft draft )
	{
		(string kind, int step) = GetStep( node, draft );

		if ( step != 0 )
		{
			draft.SayAt( node.Span.End, " " + Hits.Probe + "Count" );
			SayKind( kind, draft );
			draft.Say( ", " );
			draft.Say( step );
			draft.Say( " ); }" );
		}
	}
}
