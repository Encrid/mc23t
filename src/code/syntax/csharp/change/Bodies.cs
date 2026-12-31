// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Bodies counts the call of a function. A function with 1 expression gets a
	body for that.

	OpenArrow   A property gets a reader too.
	OpenLambda  A lambda with `=>` and 1 expression. A lambda that the code reads
	            as a tree can have no body. So the probe stands around its value.
	IsGiving    The function gives a value, so its body has a `return`.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Bodies
{
	public static void Open( SyntaxNode? node, Draft draft )
	{
		if ( node is ArrowExpressionClauseSyntax arrow && Hits.IsNumbered( node.Parent, draft ) )
		{
			OpenArrow( arrow, draft );
		}
		if ( node is BlockSyntax block && Hits.IsNumbered( node.Parent, draft ) )
		{
			draft.CopyTo( block.OpenBraceToken.Span.End );
			Hits.SayLine( node.Parent, draft );
		}
	}

	public static void Close( SyntaxNode? node, Draft draft )
	{
		if ( node is ArrowExpressionClauseSyntax arrow && Hits.IsNumbered( node.Parent, draft ) )
		{
			draft.SayAt( arrow.Expression.Span.End, node.Parent is BasePropertyDeclarationSyntax ? "; } }" : "; }" );
			draft.Skip( node.Parent!.Span.End );
		}
	}

	private static void OpenArrow( ArrowExpressionClauseSyntax node, Draft draft )
	{
		draft.SayAt( node.SpanStart, node.Parent is BasePropertyDeclarationSyntax ? "{ get {" : "{" );
		Hits.SayLine( node.Parent, draft );
		if ( node.Expression is not ThrowExpressionSyntax && IsGiving( node.Parent ) )
		{
			draft.Say( " return" );
		}
		draft.Skip( node.ArrowToken.Span.End );
	}

	public static void OpenLambda( ExpressionSyntax node, Draft draft )
	{
		if ( !IsLambda( node, draft ) )
		{
			return;
		}
		Debug.Assert( node.Parent is LambdaExpressionSyntax, "the value is all that the lambda has" );
		if ( IsTree( node.Parent, draft ) )
		{
			draft.CopyTo( node.SpanStart );
			Hits.SayPlace( Hits.Probe + "Enter", node.Parent, draft );
			draft.Say( ", " );
		}
		else
		{
			draft.SayAt( node.SpanStart, "{" );
			Hits.SayLine( node.Parent, draft );
			draft.Say( node is not ThrowExpressionSyntax && IsGivingLambda( node.Parent, draft ) ? " return " : " " );
		}
	}

	public static void CloseLambda( ExpressionSyntax node, Draft draft )
	{
		if ( IsLambda( node, draft ) )
		{
			draft.SayAt( node.Span.End, IsTree( node.Parent!, draft ) ? " )" : "; }" );
		}
	}

	private static bool IsTree( SyntaxNode node, Draft draft )
	{
		return draft.Model.GetTypeInfo( node ).ConvertedType is INamedTypeSymbol { Name: "Expression" } one
			&& one.ContainingNamespace is { Name: "Expressions", ContainingNamespace: { Name: "Linq" } outer }
			&& outer.ContainingNamespace is { Name: "System", ContainingNamespace.IsGlobalNamespace: true };
	}

	private static bool IsLambda( ExpressionSyntax node, Draft draft )
	{
		return node.Parent is LambdaExpressionSyntax one && one.ExpressionBody == node && Hits.IsNumbered( one, draft );
	}

	private static bool IsGivingLambda( SyntaxNode node, Draft draft )
	{
		return draft.Model.GetSymbolInfo( node ).Symbol is IMethodSymbol { ReturnsVoid: false } one
			&& one is not { IsAsync: true, ReturnType: INamedTypeSymbol { IsGenericType: false } };
	}

	private static bool IsGiving( SyntaxNode? node )
	{
		return node switch
		{
			MethodDeclarationSyntax one => IsValue( one.ReturnType, one.Modifiers ),
			LocalFunctionStatementSyntax one => IsValue( one.ReturnType, one.Modifiers ),
			AccessorDeclarationSyntax one => one.IsKind( SyntaxKind.GetAccessorDeclaration ),
			ConstructorDeclarationSyntax or DestructorDeclarationSyntax => false,
			_ => true,
		};
	}

	private static bool IsValue( TypeSyntax type, SyntaxTokenList modifiers )
	{
		return type is not PredefinedTypeSyntax { Keyword.RawKind: (int)SyntaxKind.VoidKeyword }
			&& (!modifiers.Any( SyntaxKind.AsyncKeyword )
				|| type is GenericNameSyntax or QualifiedNameSyntax { Right: GenericNameSyntax }
					or AliasQualifiedNameSyntax { Name: GenericNameSyntax });
	}
}
