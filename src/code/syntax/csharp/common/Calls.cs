// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Calls gives the name of a call, and tells if it has a result.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Calls
{
	public static string GetName( ExpressionSyntax node )
	{
		return node switch
		{
			InvocationExpressionSyntax one => GetName( one.Expression ),
			AwaitExpressionSyntax one => GetName( one.Expression ),
			ConditionalAccessExpressionSyntax { WhenNotNull: InvocationExpressionSyntax inner } => GetName( inner ),
			MemberAccessExpressionSyntax one => one.Name.Identifier.Text,
			MemberBindingExpressionSyntax one => one.Name.Identifier.Text,
			SimpleNameSyntax one => one.Identifier.Text,
			_ => "",
		};
	}

	public static bool IsCall( ExpressionSyntax node )
	{
		return node is InvocationExpressionSyntax { Expression: not MemberBindingExpressionSyntax }
			or ConditionalAccessExpressionSyntax
		{
			WhenNotNull: InvocationExpressionSyntax
			{ Expression: MemberBindingExpressionSyntax }
		};
	}

	public static bool IsBound( ExpressionSyntax node )
	{
		return node switch
		{
			MemberBindingExpressionSyntax or ElementBindingExpressionSyntax => true,
			InvocationExpressionSyntax one => IsBound( one.Expression ),
			MemberAccessExpressionSyntax one => IsBound( one.Expression ),
			ElementAccessExpressionSyntax one => IsBound( one.Expression ),
			ConditionalAccessExpressionSyntax one => IsBound( one.Expression ),
			PostfixUnaryExpressionSyntax one => IsBound( one.Operand ),
			_ => false,
		};
	}

	public static bool IsVoid( SemanticModel model, ExpressionSyntax node )
	{
		ExpressionSyntax call = node is ConditionalAccessExpressionSyntax one ? one.WhenNotNull : node;

		return model.GetSymbolInfo( call ).Symbol is IMethodSymbol { ReturnsVoid: true };
	}
}
