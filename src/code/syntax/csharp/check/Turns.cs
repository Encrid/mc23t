// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Turns reads the loops. A function that a library calls for each item is the
	body of a loop too.

	IsLoop       A loop, or a function for each item: its first parameter has the
	             type of the items of a collection.
	GetLoop      The innermost loop around a place, without the place itself. A
	             `return` after the place leaves all loops, and a `break` leaves
	             the innermost one.
	IsAtEnd      After the place comes an exception, or the program stops.
	IsTurned     The start of a loop runs 1 time.
	EndsWith     The place, or a line after it in the same block, ends the loop. A
	             `continue` before that line goes on.
	IsVarying    The loop declares the thing or sets it.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Turns
{
	public static bool IsLoop( SyntaxNode node, Code code )
	{
		return node is ForStatementSyntax or CommonForEachStatementSyntax or WhileStatementSyntax or DoStatementSyntax
			|| (node is LambdaExpressionSyntax one && IsForItems( one, code ));
	}

	private static bool IsForItems( LambdaExpressionSyntax node, Code code )
	{
		if ( code.GetSymbol( node ) is not IMethodSymbol { Parameters: [IParameterSymbol first, ..] }
			|| node.Parent?.Parent?.Parent is not InvocationExpressionSyntax call
			|| Places.IsOurs( code.GetSymbol( call ) ) )
		{
			return false;
		}
		foreach ( ArgumentSyntax one in call.ArgumentList.Arguments )
		{
			if ( HasItem( code.GetGiven( one.Expression ), first.Type ) )
			{
				return true;
			}
		}
		return call.Expression is MemberAccessExpressionSyntax to
			&& HasItem( code.GetGiven( to.Expression ), first.Type );
	}

	private static bool HasItem( ITypeSymbol? type, ITypeSymbol item )
	{
		if ( type is IArrayTypeSymbol array )
		{
			return SymbolEqualityComparer.Default.Equals( array.ElementType, item );
		}
		foreach ( INamedTypeSymbol one in type?.AllInterfaces ?? [] )
		{
			if ( IsItemsOf( one, item ) )
			{
				return true;
			}
		}
		return type is INamedTypeSymbol self && IsItemsOf( self, item );
	}

	private static bool IsItemsOf( INamedTypeSymbol type, ITypeSymbol item )
	{
		return type.OriginalDefinition.SpecialType == SpecialType.System_Collections_Generic_IEnumerable_T
			&& SymbolEqualityComparer.Default.Equals( type.TypeArguments[0], item );
	}

	public static SyntaxNode? GetBody( SyntaxNode loop )
	{
		return loop switch
		{
			ForStatementSyntax one => one.Statement,
			CommonForEachStatementSyntax one => one.Statement,
			WhileStatementSyntax one => one.Statement,
			DoStatementSyntax one => one.Statement,
			LambdaExpressionSyntax one => one.Body,
			_ => null,
		};
	}

	private static bool IsTurned( SyntaxNode node )
	{
		return node.Parent switch
		{
			ForStatementSyntax one => node != one.Declaration
				&& (node is not ExpressionSyntax first || !one.Initializers.Contains( first )),
			CommonForEachStatementSyntax one => node == one.Statement,
			_ => true,
		};
	}

	public static bool IsAtEnd( SyntaxNode node, Code code )
	{
		for ( SyntaxNode? one = node; one is not (null or MemberDeclarationSyntax); one = one.Parent )
		{
			if ( one is ThrowStatementSyntax or ThrowExpressionSyntax || (one is InvocationExpressionSyntax
				&& code.GetSymbol( one ) is IMethodSymbol call && IsLast( call )) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsLast( IMethodSymbol function )
	{
		foreach ( AttributeData one in function.GetAttributes() )
		{
			if ( one.AttributeClass?.Name == "DoesNotReturnAttribute" )
			{
				return true;
			}
		}
		return false;
	}

	public static SyntaxNode? GetLoop( SyntaxNode node, Code code )
	{
		SyntaxNode? found = null;
		bool isLeft = false;
		bool isBroken = false;

		for ( SyntaxNode one = node; found is null && one.Parent is SyntaxNode parent; one = parent )
		{
			isLeft |= EndsWith( one, SyntaxKind.ReturnStatement, code )
				|| EndsWith( one, SyntaxKind.ThrowStatement, code );
			isBroken = (isBroken || EndsWith( one, SyntaxKind.BreakStatement, code ))
				&& parent is not SwitchStatementSyntax;
			if ( IsLoop( parent, code ) && IsTurned( one ) )
			{
				found = isBroken || (isLeft && parent is not LambdaExpressionSyntax) ? null : parent;
				isBroken = false;
			}
			isLeft = isLeft && parent is not LambdaExpressionSyntax;
		}
		Debug.Assert( found is null || found.Span.Contains( node.Span ), "a loop holds its turns" );
		return found;
	}

	private static bool EndsWith( SyntaxNode node, SyntaxKind kind, Code code )
	{
		SyntaxList<StatementSyntax> lines = node.Parent switch
		{
			BlockSyntax one => one.Statements,
			SwitchSectionSyntax one => one.Statements,
			_ => default,
		};
		int first = node is StatementSyntax line ? lines.IndexOf( line ) : -1;

		for ( int at = first; at >= 0 && at < lines.Count; at++ )
		{
			if ( lines[at].IsKind( kind ) || HasContinue( lines[at], code ) )
			{
				return lines[at].IsKind( kind );
			}
		}
		return node.IsKind( kind );
	}

	private static bool HasContinue( SyntaxNode node, Code code )
	{
		code.Uses.Start( node );
		while ( code.Uses.TryNext( out SyntaxNode? one ) )
		{
			if ( one is ContinueStatementSyntax )
			{
				return true;
			}
		}
		return false;
	}

	public static bool IsVarying( SyntaxNode node, SyntaxNode loop, Code code )
	{
		code.Parts.Start( node );
		while ( code.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one is IdentifierNameSyntax && code.GetSymbol( one ) is ISymbol symbol
				&& symbol is ILocalSymbol or IParameterSymbol && ChangesIn( symbol, loop, code ) )
			{
				return true;
			}
		}
		return false;
	}

	public static bool ChangesIn( ISymbol? symbol, SyntaxNode loop, Code code )
	{
		if ( Places.GetSyntax( symbol ) is SyntaxNode place && place.SyntaxTree == loop.SyntaxTree
			&& loop.Span.Contains( place.Span ) )
		{
			return true;
		}
		code.Uses.Start( loop );
		while ( code.Uses.TryNext( out SyntaxNode? one ) )
		{
			if ( Kinds.GetTarget( one ) is IdentifierNameSyntax target
				&& SymbolEqualityComparer.Default.Equals( code.GetSymbol( target ), symbol ) )
			{
				return true;
			}
		}
		return false;
	}
}
