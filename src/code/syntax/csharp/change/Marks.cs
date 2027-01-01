// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Marks writes what stands before a part of the source and after it. A branch
	gets a call of the probe in both ways.

	Open  The outer part comes first: the count of the branch, the call that can
	      fail, the resource. Close goes the other way.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Marks
{
	public static void Open( SyntaxNode? node, Draft draft )
	{
		Debug.Assert( node is null || draft.IsBefore( node.Span.End ), "the walk goes forward" );
		Bodies.Open( node, draft );
		Switches.Open( node, draft );
		if ( node is ExpressionStatementSyntax line )
		{
			Refusals.OpenLine( line, draft );
			Pairs.OpenLine( line, draft );
			Resources.OpenLine( line, draft );
			Makers.OpenLine( line, draft );
			Refusals.DropResult( line, draft );
		}
		if ( node is ExpressionSyntax value )
		{
			OpenValue( value, draft );
		}
	}

	private static void OpenValue( ExpressionSyntax node, Draft draft )
	{
		Debug.Assert( draft.IsBefore( node.Span.End ), "the walk goes forward" );
		Switches.OpenCase( node, draft );
		Bodies.OpenLambda( node, draft );
		Values.OpenTurn( node, draft );
		Values.Open( node, draft );
		Values.OpenKept( node, draft );
		Refusals.Open( node, draft );
		Pairs.Open( node, draft );
		Makers.Open( node, draft );
		Owners.Open( node, draft );
		Resources.Open( node, draft );
	}

	private static void CloseValue( ExpressionSyntax node, Draft draft )
	{
		Debug.Assert( draft.IsBefore( node.Span.End ), "the walk goes forward" );
		Resources.Close( node, draft );
		Owners.Close( node, draft );
		Makers.Close( node, draft );
		Pairs.Close( node, draft );
		Refusals.Close( node, draft );
		Values.CloseKept( node, draft );
		Values.Close( node, draft );
		Values.CloseTurn( node, draft );
		Bodies.CloseLambda( node, draft );
		Switches.CloseCase( node, draft );
	}

	public static void Close( SyntaxNode? node, Draft draft )
	{
		Debug.Assert( node is null || draft.IsBefore( node.Span.End ), "the walk goes forward" );
		if ( node is ExpressionSyntax value )
		{
			CloseValue( value, draft );
		}
		if ( node is ExpressionStatementSyntax line )
		{
			Makers.CloseLine( line, draft );
			Resources.CloseLine( line, draft );
			Pairs.CloseLine( line, draft );
			Refusals.CloseLine( line, draft );
		}
		Switches.Close( node, draft );
		Bodies.Close( node, draft );
	}
}
