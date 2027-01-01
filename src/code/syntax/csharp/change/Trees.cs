// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Trees finds the code that the program reads as a tree. Such code can have no
	body, no variable and no `throw`.

	Has         A lambda around the place becomes a tree, and with it each lambda
	            in it.
	IsUnproved  A lambda of a tree that gives no value. No probe can stand there.
	IsBare      The compiler tells the type that such a value gets, and no call can
	            find it again.
	SayType     The type of a value that goes through a probe. A value such as
	            `null`, `new()`, a lambda or a constant has it only from its place.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Trees
{
	public static bool Has( SyntaxNode node, SemanticModel model )
	{
		for ( SyntaxNode? one = node; one is not null; one = one.Parent )
		{
			if ( one is AnonymousFunctionExpressionSyntax && IsTree( model.GetTypeInfo( one ).ConvertedType ) )
			{
				return true;
			}
		}
		return false;
	}

	public static bool IsUnproved( SyntaxNode node, SemanticModel model )
	{
		return node is LambdaExpressionSyntax && Has( node, model )
			&& model.GetSymbolInfo( node ).Symbol is IMethodSymbol { ReturnsVoid: true };
	}

	private static bool IsTree( ITypeSymbol? type )
	{
		return type is INamedTypeSymbol { Name: "Expression" } one
			&& one.ContainingNamespace is { Name: "Expressions", ContainingNamespace: { Name: "Linq" } outer }
			&& outer.ContainingNamespace is { Name: "System", ContainingNamespace.IsGlobalNamespace: true };
	}

	public static void SayType( ExpressionSyntax node, Draft draft )
	{
		TypeInfo known = draft.Model.GetTypeInfo( node );

		if ( known.ConvertedType is ITypeSymbol wanted && (known.Type is null || IsBare( node )
			|| (known.Type.IsValueType && !SymbolEqualityComparer.Default.Equals( known.Type, wanted ))) )
		{
			draft.Say( "<" );
			TypeNames.Say( wanted, draft );
			draft.Say( ">" );
		}
	}

	private static bool IsBare( ExpressionSyntax node )
	{
		while ( node is ParenthesizedExpressionSyntax inner )
		{
			node = inner.Expression;
		}
		return node is ImplicitObjectCreationExpressionSyntax or InterpolatedStringExpressionSyntax
			|| node.IsKind( SyntaxKind.DefaultLiteralExpression );
	}
}
