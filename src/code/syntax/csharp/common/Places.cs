// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Places finds the functions, their bodies and their conditions.

	GetPath       The file that declares a thing. A thing of others has an empty
	              one, and IsOurs is false.
	FindFunction  The function around a place. A start value of a field is in none.
	IsCondition   The place decides alone which way the code goes. A part of `&&`
	              or `||` does that, and not the whole.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Places
{
	public static string GetPath( ISymbol? symbol )
	{
		foreach ( Location one in symbol?.Locations ?? [] )
		{
			if ( one.IsInSource )
			{
				return one.SourceTree!.FilePath;
			}
		}
		return "";
	}

	public static bool IsOurs( ISymbol? symbol )
	{
		return GetPath( symbol ).Length > 0;
	}

	public static SyntaxNode? GetSyntax( ISymbol? symbol )
	{
		return symbol is null || symbol.DeclaringSyntaxReferences.IsEmpty
			? null : symbol.DeclaringSyntaxReferences[0].GetSyntax();
	}

	public static SyntaxNode? FindFunction( SyntaxNode node )
	{
		for ( SyntaxNode? one = node; one is not null; one = one.Parent )
		{
			if ( IsFunction( one ) )
			{
				return one;
			}
		}
		return null;
	}

	public static bool IsCondition( SyntaxNode node )
	{
		return node is ExpressionSyntax value && !IsLogical( value ) && node.Parent switch
		{
			IfStatementSyntax one => one.Condition == node,
			WhileStatementSyntax one => one.Condition == node,
			DoStatementSyntax one => one.Condition == node,
			ForStatementSyntax one => one.Condition == node,
			ConditionalExpressionSyntax one => one.Condition == node,
			WhenClauseSyntax or CatchFilterClauseSyntax => true,
			BinaryExpressionSyntax one => IsLogical( one ),
			_ => false,
		};
	}

	public static bool IsFunction( SyntaxNode node )
	{
		return node is BaseMethodDeclarationSyntax or LocalFunctionStatementSyntax or AccessorDeclarationSyntax
			or PropertyDeclarationSyntax { ExpressionBody: not null }
			or IndexerDeclarationSyntax { ExpressionBody: not null };
	}

	public static SyntaxNode? GetBody( SyntaxNode node )
	{
		return node switch
		{
			BaseMethodDeclarationSyntax one => (SyntaxNode?)one.Body ?? one.ExpressionBody,
			LocalFunctionStatementSyntax one => (SyntaxNode?)one.Body ?? one.ExpressionBody,
			AccessorDeclarationSyntax one => (SyntaxNode?)one.Body ?? one.ExpressionBody,
			PropertyDeclarationSyntax one => one.ExpressionBody,
			IndexerDeclarationSyntax one => one.ExpressionBody,
			_ => null,
		};
	}

	public static string GetName( SyntaxNode? node )
	{
		return (node is AccessorDeclarationSyntax ? node.Parent?.Parent : node) switch
		{
			MethodDeclarationSyntax one => one.Identifier.Text,
			ConstructorDeclarationSyntax one => one.Identifier.Text,
			LocalFunctionStatementSyntax one => one.Identifier.Text,
			PropertyDeclarationSyntax one => one.Identifier.Text,
			_ => "",
		};
	}

	public static bool IsLogical( ExpressionSyntax node )
	{
		while ( node is ParenthesizedExpressionSyntax || node.IsKind( SyntaxKind.LogicalNotExpression ) )
		{
			node = node is ParenthesizedExpressionSyntax inner
				? inner.Expression : ((PrefixUnaryExpressionSyntax)node).Operand;
		}
		return node.IsKind( SyntaxKind.LogicalAndExpression ) || node.IsKind( SyntaxKind.LogicalOrExpression );
	}
}
