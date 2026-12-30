// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Places finds the functions, their bodies and their conditions.

===============================================================================
*/

using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Places
{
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
		return node switch
		{
			MethodDeclarationSyntax one => one.Identifier.Text,
			ConstructorDeclarationSyntax one => one.Identifier.Text,
			LocalFunctionStatementSyntax one => one.Identifier.Text,
			PropertyDeclarationSyntax one => one.Identifier.Text,
			AccessorDeclarationSyntax one => GetName( one.Parent?.Parent ),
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

	public static ExpressionSyntax[] GetConditions( SyntaxNode node )
	{
		IEnumerable<ExpressionSyntax?> found = node switch
		{
			IfStatementSyntax one => [one.Condition],
			WhileStatementSyntax one => [one.Condition],
			DoStatementSyntax one => [one.Condition],
			ForStatementSyntax one => [one.Condition],
			ConditionalExpressionSyntax one => [one.Condition],
			WhenClauseSyntax one => [one.Condition],
			CatchFilterClauseSyntax one => [one.FilterExpression],
			BinaryExpressionSyntax one when IsLogical( one ) => [one.Left, one.Right],
			_ => [],
		};

		return [.. found.OfType<ExpressionSyntax>().Where( one => !IsLogical( one ) )];
	}
}
