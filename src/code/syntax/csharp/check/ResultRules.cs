// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	ResultRules finds a result that the code drops. IDE0058 finds a call that
	stands alone. It does not find these forms.

	IsDiscard  `_ = call()`. A variable with the name `_` is no discard.
	IsLost     A lambda or a function with `=>` gives nothing, and its call gives
	           a value.
	IsNothing  The function gives nothing, also when its caller waits for it.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class ResultRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( IsDiscard( node, report ) )
		{
			report.Add( "results", node, "'_ =' drops a result: use it, or give nothing" );
		}
		if ( IsLost( node, report ) )
		{
			report.Add( "results", node, "'=>' drops the result of its call: use it, or give nothing" );
		}
	}

	private static bool IsDiscard( SyntaxNode node, Report report )
	{
		return node is AssignmentExpressionSyntax { Left: IdentifierNameSyntax { Identifier.Text: "_" } left }
			&& report.Model.GetSymbolInfo( left ).Symbol is null or IDiscardSymbol;
	}

	private static bool IsLost( SyntaxNode node, Report report )
	{
		(ExpressionSyntax? value, IMethodSymbol? owner) = node switch
		{
			LambdaExpressionSyntax one => (one.ExpressionBody,
				report.Model.GetSymbolInfo( one ).Symbol as IMethodSymbol),
			ArrowExpressionClauseSyntax { Parent: SyntaxNode one } made => (made.Expression,
				report.Model.GetDeclaredSymbol( one ) as IMethodSymbol),
			_ => (null, null),
		};

		return owner is not null && IsNothing( owner ) && value is InvocationExpressionSyntax or AwaitExpressionSyntax
			&& report.Model.GetTypeInfo( value ).Type is { SpecialType: not SpecialType.System_Void };
	}

	private static bool IsNothing( IMethodSymbol owner )
	{
		return owner.ReturnsVoid || owner is { IsAsync: true, ReturnType: INamedTypeSymbol { IsGenericType: false } };
	}
}
