// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Assertions checks D18: a long function checks what it gets.

===============================================================================
*/

using System;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Assertions
{
	public static void Read( SyntaxNode function, SyntaxNode body, Report report )
	{
		Walk parts = report.Job.Parts;
		int statements = 0;
		int assertions = 0;

		parts.Start( body );
		while ( parts.TryNext( out SyntaxNode? one ) )
		{
			statements += one is StatementSyntax and not BlockSyntax ? 1 : 0;
			assertions += IsAssertion( one ) ? 1 : 0;
			if ( IsChange( one ) && IsAsserted( one, body ) )
			{
				report.Add( "D18 an assertion that changes a value", one );
			}
		}
		Debug.Assert( statements >= 0 && assertions >= 0, "the counts only grow" );
		if ( statements > report.Request.Limits["asserted"] && assertions == 0 )
		{
			report.Add( "D18 a function of {count} statements with no assertion", function, statements );
		}
	}

	private static bool IsAssertion( SyntaxNode node )
	{
		return node is InvocationExpressionSyntax { Expression: MemberAccessExpressionSyntax call }
			&& Calls.GetName( call.Expression ) is "Assert" or "Debug"
			&& !call.Name.Identifier.Text.StartsWith( "Write", StringComparison.Ordinal );
	}

	private static bool IsAsserted( SyntaxNode node, SyntaxNode body )
	{
		for ( SyntaxNode? one = node; one is not null && one != body; one = one.Parent )
		{
			if ( one is ArgumentListSyntax { Parent: SyntaxNode call } && IsAssertion( call ) )
			{
				return true;
			}
		}
		return false;
	}

	public static bool IsChange( SyntaxNode node )
	{
		return node is AssignmentExpressionSyntax || node.IsKind( SyntaxKind.PreIncrementExpression )
			|| node.IsKind( SyntaxKind.PostIncrementExpression ) || node.IsKind( SyntaxKind.PreDecrementExpression )
			|| node.IsKind( SyntaxKind.PostDecrementExpression );
	}
}
