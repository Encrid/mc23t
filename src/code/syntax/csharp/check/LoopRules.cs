// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	LoopRules checks what a loop does with the rows: Data in code.md.

	IsAsking  The test of a place in use holds the whole turn, or a `continue`.
	          The code that fills the list of places and the search for 1 place
	          may ask.
	IsMark    The test: no value, or the field Live. A place is an item of an array
	          or a list.
	IsPassed  The loop calls 1 delegate or 1 abstract function again and again, and
	          gives it a different row each time. A range of rows is no row.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class LoopRules
{
	public static void Read( SyntaxNode node, Code code )
	{
		if ( Turns.IsLoop( node, code ) && IsAsking( node, code ) )
		{
			code.Add( "data the loop asks if a place is in use: walk a list of the rows in use", node, "" );
		}
		if ( node is InvocationExpressionSyntax call && code.GetSymbol( call ) is IMethodSymbol to
			&& (to.MethodKind == MethodKind.DelegateInvoke || (Places.IsOurs( to ) && to.IsAbstract))
			&& IsPassed( call, code ) )
		{
			code.Add( "data the loop calls '{name}' for each row: give it all rows", node,
				Calls.GetName( call.Expression ) );
		}
	}

	private static bool IsAsking( SyntaxNode loop, Code code )
	{
		return Turns.GetBody( loop ) switch
		{
			ExpressionSyntax one => HasMark( one, loop, code ),
			BlockSyntax one => GetQuestion( one ) is IfStatementSyntax first && HasMark( first.Condition, loop, code )
				&& (IsContinue( first.Statement ) || (one.Statements[^1] == first && IsWhole( first, code ))),
			IfStatementSyntax one => HasMark( one.Condition, loop, code ) && IsWhole( one, code ),
			_ => false,
		};
	}

	private static StatementSyntax? GetQuestion( BlockSyntax body )
	{
		foreach ( StatementSyntax line in body.Statements )
		{
			if ( line is not (LocalDeclarationStatementSyntax or ExpressionStatementSyntax) )
			{
				return line;
			}
		}
		return null;
	}

	private static bool IsWhole( IfStatementSyntax node, Code code )
	{
		return node.Else is null && !Stops( node, code );
	}

	private static bool IsContinue( StatementSyntax node )
	{
		return node is ContinueStatementSyntax or BlockSyntax { Statements: [ContinueStatementSyntax] };
	}

	private static bool Stops( SyntaxNode node, Code code )
	{
		code.Parts.Start( node );
		while ( code.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one is ReturnStatementSyntax or BreakStatementSyntax
				or ElementAccessExpressionSyntax
				{
					ArgumentList.Arguments: [{ Expression: PostfixUnaryExpressionSyntax }]
				} || (one is InvocationExpressionSyntax call && Calls.GetName( call ) == "Add") )
			{
				return true;
			}
		}
		return false;
	}

	private static bool HasMark( ExpressionSyntax node, SyntaxNode loop, Code code )
	{
		code.Parts.Start( node );
		while ( code.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one is ExpressionSyntax part && IsPart( part, node ) && IsMark( part, loop, code ) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsPart( ExpressionSyntax node, ExpressionSyntax whole )
	{
		for ( SyntaxNode? one = node; one != whole; one = one.Parent )
		{
			if ( one is null || !IsJoint( one.Parent ) )
			{
				return false;
			}
		}
		return true;
	}

	private static bool IsJoint( SyntaxNode? node )
	{
		return node is ParenthesizedExpressionSyntax || node.IsKind( SyntaxKind.LogicalAndExpression )
			|| node.IsKind( SyntaxKind.LogicalOrExpression ) || node.IsKind( SyntaxKind.LogicalNotExpression );
	}

	private static bool IsMark( ExpressionSyntax node, SyntaxNode loop, Code code )
	{
		return node switch
		{
			MemberAccessExpressionSyntax { Name.Identifier.Text: "Live" or "IsLive" } one
				=> IsPlace( one.Expression, loop, code ),
			IsPatternExpressionSyntax one => IsNothing( one.Pattern ) && IsPlace( one.Expression, loop, code ),
			BinaryExpressionSyntax { Right.RawKind: (int)SyntaxKind.NullLiteralExpression } one
				=> IsPlace( one.Left, loop, code ),
			_ => false,
		};
	}

	private static bool IsNothing( PatternSyntax node )
	{
		PatternSyntax inner = node is UnaryPatternSyntax one ? one.Pattern : node;

		return inner is ConstantPatternSyntax { Expression.RawKind: (int)SyntaxKind.NullLiteralExpression }
			or RecursivePatternSyntax { Type: null, PositionalPatternClause: null };
	}

	private static bool IsPlace( ExpressionSyntax node, SyntaxNode loop, Code code )
	{
		SyntaxNode? source = Places.GetSyntax( code.GetSymbol( node ) );
		ExpressionSyntax? value = Sides.FindStart( source );

		Debug.Assert( Turns.IsLoop( loop, code ), "only a loop has places" );
		if ( value is RefExpressionSyntax row )
		{
			value = row.Expression;
		}
		if ( (value ?? node) is ElementAccessExpressionSyntax { ArgumentList.Arguments: [{ Expression: var at }] } )
		{
			return at is IdentifierNameSyntax && Turns.ChangesIn( code.GetSymbol( at ), loop, code );
		}
		if ( source?.Parent == loop && loop is SimpleLambdaExpressionSyntax )
		{
			return loop.Parent?.Parent?.Parent is InvocationExpressionSyntax
			{
				Expression: MemberAccessExpressionSyntax to
			} && IsOpen( code.GetGiven( to.Expression ) );
		}
		return source is not null && loop is CommonForEachStatementSyntax each
			&& (source == loop || Sides.FindOwner( source ) == loop) && IsOpen( code.GetGiven( each.Expression ) );
	}

	private static bool IsOpen( ITypeSymbol? type )
	{
		return type is IArrayTypeSymbol or { Name: "List" or "Span" or "ReadOnlySpan" };
	}

	private static bool IsPassed( InvocationExpressionSyntax call, Code code )
	{
		SyntaxNode? loop = Turns.GetLoop( call, code );

		while ( loop is not null && !IsSame( call, loop, code ) )
		{
			loop = Turns.GetLoop( loop, code );
		}
		return loop is not null;
	}

	private static bool IsSame( InvocationExpressionSyntax call, SyntaxNode loop, Code code )
	{
		if ( Turns.IsVarying( call.Expression, loop, code ) )
		{
			return false;
		}
		foreach ( ArgumentSyntax one in call.ArgumentList.Arguments )
		{
			if ( code.GetGiven( one.Expression ) is not { Name: "Span" or "ReadOnlySpan" }
				&& Turns.IsVarying( one.Expression, loop, code ) )
			{
				return true;
			}
		}
		return false;
	}
}
