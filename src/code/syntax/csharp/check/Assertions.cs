// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Assertions checks D18: a long function checks what it gets.

===============================================================================
*/

using System;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Assertions
{
	public static void Read( SyntaxNode function, Report report )
	{
		SyntaxNode body = Places.GetBody( function )!;
		int statements = body.DescendantNodes().Count( one => one is StatementSyntax and not BlockSyntax );
		InvocationExpressionSyntax[] asserts = [.. body.DescendantNodes().OfType<InvocationExpressionSyntax>()
			.Where( IsAssertion )];

		if ( statements > report.Request.Limits["asserted"] && asserts.Length == 0 )
		{
			report.Add( "D18", function, $"a function of {statements} statements with no assertion" );
		}
		foreach ( InvocationExpressionSyntax one in asserts.Where( one
			=> one.ArgumentList.DescendantNodes().Any( IsChange ) ) )
		{
			report.Add( "D18", one, "an assertion that changes a value" );
		}
	}

	private static bool IsAssertion( InvocationExpressionSyntax node )
	{
		return node.Expression is MemberAccessExpressionSyntax { Expression: var owner }
			&& owner.ToString().Split( '.' )[^1] is "Assert" or "Debug"
				&& !node.ToString().StartsWith( "Debug.Write", StringComparison.Ordinal );
	}

	private static bool IsChange( SyntaxNode node )
	{
		return node is AssignmentExpressionSyntax || node.IsKind( SyntaxKind.PreIncrementExpression )
			|| node.IsKind( SyntaxKind.PostIncrementExpression ) || node.IsKind( SyntaxKind.PreDecrementExpression )
			|| node.IsKind( SyntaxKind.PostDecrementExpression );
	}
}
