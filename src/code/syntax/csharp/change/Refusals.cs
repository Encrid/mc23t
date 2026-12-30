// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Refusals changes the calls that a test can refuse. The probe answers in place
	of the call.

	Open         A call with a result becomes a condition. Each result of the plan
	             is a row, and the first one counts the call.
	OpenLine     A call with no result becomes an `if`, and its results throw.
	DropResult   A condition cannot stand alone on a line.
	Check        A form that the change cannot write.

===============================================================================
*/

using System;
using System.Diagnostics;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Refusals
{
	private const string Probe = "global::Toolchain.Probe.";

	private static bool IsListed( ExpressionSyntax node, Draft draft )
	{
		if ( Calls.IsCall( node ) )
		{
			foreach ( Result one in draft.Request.Calls )
			{
				if ( one.Call == Calls.GetName( node ) )
				{
					return true;
				}
			}
		}
		return false;
	}

	private static bool IsVoid( ExpressionSyntax node, Draft draft )
	{
		return Calls.IsVoid( draft.Model, node );
	}

	private static void Check( ExpressionSyntax node, Draft draft )
	{
		draft.CopyTo( node.SpanStart );
		if ( Calls.IsBound( node ) )
		{
			draft.Refuse( "copy the call of '{name}' follows a `?.` and one more member: divide the line",
				Calls.GetName( node ) );
		}
		if ( IsVoid( node, draft ) && node.Parent is not ExpressionStatementSyntax )
		{
			draft.Refuse( "copy the call of '{name}' has no result, and is no line of its own", Calls.GetName( node ) );
		}
	}

	private static void SayTest( Result one, bool isFirst, Draft draft )
	{
		draft.Say( Probe );
		draft.Say( isFirst ? "Refuse( \"" : "RefuseSame( \"" );
		draft.Say( one.Call );
		draft.Say( "\", \"" );
		draft.Say( one.Key );
		draft.Say( "\" )" );
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		string before = "";

		if ( !IsListed( node, draft ) )
		{
			return;
		}
		Check( node, draft );
		if ( IsVoid( node, draft ) )
		{
			return;
		}
		draft.SayAt( node.SpanStart, "(" );
		foreach ( Result one in draft.Request.Calls )
		{
			if ( one.Call == Calls.GetName( node ) )
			{
				SayTest( one, before != one.Call, draft );
				SayValue( one, draft );
				before = one.Call;
			}
		}
		Debug.Assert( before.Length > 0, "the plan has the call" );
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		if ( IsListed( node, draft ) && !IsVoid( node, draft ) )
		{
			draft.SayAt( node.Span.End, ")" );
		}
	}

	public static void OpenLine( ExpressionStatementSyntax node, Draft draft )
	{
		string before = "";

		if ( !IsListed( node.Expression, draft ) || !IsVoid( node.Expression, draft ) )
		{
			return;
		}
		draft.SayAt( node.SpanStart, "{ " );
		foreach ( Result one in draft.Request.Calls )
		{
			if ( one.Call == Calls.GetName( node.Expression ) )
			{
				SayLine( one, before != one.Call, draft );
				before = one.Call;
			}
		}
		Debug.Assert( before.Length > 0, "the plan has the call" );
		draft.Say( "{ " );
	}

	private static void SayValue( Result one, Draft draft )
	{
		if ( one.Value.Length == 0 )
		{
			draft.Refuse( "copy '{name}' has a result, and its value in [fail.calls] is empty", one.Call );
		}
		draft.Say( " ? " );
		draft.Say( one.Value == "null" ? "default!" : one.Value );
		draft.Say( " : " );
	}

	private static void SayLine( Result one, bool isFirst, Draft draft )
	{
		if ( !one.Value.StartsWith( "throw ", StringComparison.Ordinal ) )
		{
			draft.Refuse( "copy '{name}' has no result, and its value in [fail.calls] does not throw", one.Call );
		}
		draft.Say( "if ( " );
		SayTest( one, isFirst, draft );
		draft.Say( " ) { " );
		draft.Say( one.Value );
		draft.Say( "; } else " );
	}

	public static void DropResult( ExpressionStatementSyntax node, Draft draft )
	{
		if ( IsListed( node.Expression, draft ) && !IsVoid( node.Expression, draft ) )
		{
			draft.SayAt( node.SpanStart, "_ = " );
		}
	}

	public static void CloseLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( IsListed( node.Expression, draft ) && IsVoid( node.Expression, draft ) )
		{
			draft.SayAt( node.Span.End, " } }" );
		}
	}
}
