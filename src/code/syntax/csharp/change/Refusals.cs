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
	IsListed     A test can make the same calls, and these are never refused.
	Check        A form that the change cannot write.
	CheckValue   The compiler would name a wrong value at a line of the copy. So
	             the same compiler looks here if the value fits the call.

===============================================================================
*/

using System;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Refusals
{
	private const string Probe = "global::Toolchain.Probe.";

	private static bool IsListed( ExpressionSyntax node, Draft draft )
	{
		if ( Calls.IsCall( node ) && draft.Path.StartsWith( "src/", StringComparison.Ordinal ) )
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
		if ( Trees.Has( node, draft.Model ) )
		{
			draft.Refuse( "copy the call of '{name}' stands in a lambda that is read as a tree: move it out",
				Calls.GetName( node ) );
		}
		if ( IsVoid( node, draft ) && node.Parent is not ExpressionStatementSyntax )
		{
			draft.Refuse( "copy the call of '{name}' has no result, and is no line of its own", Calls.GetName( node ) );
		}
	}

	private static void SayProbe( ExpressionSyntax node, string call, Draft draft )
	{
		Debug.Assert( IsListed( node, draft ), "only a call of the plan has a place" );
		draft.Say( Probe );
		draft.Say( call );
		draft.Say( "( \"" );
		int start = draft.Length;

		CallPlaces.Say( node, draft );
		if ( call == "Refuse" )
		{
			draft.AddAsked( start, Calls.GetName( node ) );
		}
	}

	private static void SayTest( ExpressionSyntax node, string key, Draft draft )
	{
		bool isFirst = key == GetFirst( node, draft );

		SayProbe( node, isFirst ? "Refuse" : "RefuseSame", draft );
		draft.Say( "\", \"" );
		draft.Say( key );
		draft.Say( "\" )" );
	}

	private static string GetFirst( ExpressionSyntax node, Draft draft )
	{
		foreach ( Result one in draft.Request.Calls )
		{
			if ( one.Call == Calls.GetName( node ) )
			{
				return one.Key;
			}
		}
		return "";
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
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
				SayTest( node, one.Key, draft );
				SayValue( node, one, draft );
			}
		}
		Debug.Assert( draft.IsBefore( node.SpanStart ), "the call itself follows" );
		SayProbe( node, "Pass", draft );
		draft.Say( "\", " );
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		if ( IsListed( node, draft ) && !IsVoid( node, draft ) )
		{
			draft.SayAt( node.Span.End, " ))" );
		}
	}

	public static void OpenLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( !IsListed( node.Expression, draft ) || !IsVoid( node.Expression, draft ) )
		{
			return;
		}
		draft.SayAt( node.SpanStart, "{ " );
		foreach ( Result one in draft.Request.Calls )
		{
			if ( one.Call == Calls.GetName( node.Expression ) )
			{
				SayLine( node.Expression, one, draft );
			}
		}
		draft.Say( "{ " );
	}

	private static void CheckValue( ExpressionSyntax node, Result one, Draft draft )
	{
		ExpressionSyntax value = SyntaxFactory.ParseExpression( one.Value );
		ITypeSymbol? type = draft.Model.GetTypeInfo( node ).Type;

		Debug.Assert( one.Value.Length > 0, "an empty result has a fault of its own" );
		if ( value is ThrowExpressionSyntax thrown )
		{
			value = thrown.Expression;
			type = draft.Model.Compilation.GetTypeByMetadataName( "System.Exception" );
		}
		if ( value.IsKind( SyntaxKind.NullLiteralExpression ) )
		{
			return;
		}
		if ( value.ContainsDiagnostics || type is null
			|| !draft.Model.ClassifyConversion( node.SpanStart, value, type ).IsImplicit )
		{
			draft.Refuse( "copy [fail.calls] gives '{name}' a result that this call cannot have", one.Key );
		}
	}

	private static void SayValue( ExpressionSyntax node, Result one, Draft draft )
	{
		if ( one.Value.Length == 0 )
		{
			draft.Refuse( "copy '{name}' has a result, and its value in [fail.calls] is empty", one.Call );
		}
		else
		{
			CheckValue( node, one, draft );
		}
		draft.Say( " ? " );
		draft.Say( one.Value == "null" ? "default!" : one.Value );
		draft.Say( " : " );
	}

	private static void SayLine( ExpressionSyntax node, Result one, Draft draft )
	{
		Debug.Assert( IsVoid( node, draft ), "a call with a result becomes a condition" );
		if ( !one.Value.StartsWith( "throw ", StringComparison.Ordinal ) )
		{
			draft.Refuse( "copy '{name}' has no result, and its value in [fail.calls] does not throw", one.Call );
		}
		else
		{
			CheckValue( node, one, draft );
		}
		draft.Say( "if ( " );
		SayTest( node, one.Key, draft );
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
			draft.SayAt( node.Span.End, " " );
			SayProbe( node.Expression, "Ran", draft );
			draft.Say( "\" ); } }" );
		}
	}
}
