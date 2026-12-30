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
		ExpressionSyntax? last = node;

		while ( last is InvocationExpressionSyntax or AwaitExpressionSyntax
			or ConditionalAccessExpressionSyntax { WhenNotNull: InvocationExpressionSyntax } )
		{
			last = GetInner( last );
		}
		return last switch
		{
			MemberAccessExpressionSyntax one => one.Name.Identifier.Text,
			MemberBindingExpressionSyntax one => one.Name.Identifier.Text,
			SimpleNameSyntax one => one.Identifier.Text,
			_ => "",
		};
	}

	private static ExpressionSyntax? GetInner( ExpressionSyntax node )
	{
		return node switch
		{
			InvocationExpressionSyntax one => one.Expression,
			AwaitExpressionSyntax one => one.Expression,
			ConditionalAccessExpressionSyntax one => one.WhenNotNull,
			_ => null,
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
		ExpressionSyntax? first = node;

		while ( first is not (null or MemberBindingExpressionSyntax or ElementBindingExpressionSyntax) )
		{
			first = first switch
			{
				InvocationExpressionSyntax one => one.Expression,
				MemberAccessExpressionSyntax one => one.Expression,
				ElementAccessExpressionSyntax one => one.Expression,
				ConditionalAccessExpressionSyntax one => one.Expression,
				PostfixUnaryExpressionSyntax one => one.Operand,
				_ => null,
			};
		}
		return first is not null;
	}

	public static bool IsVoid( SemanticModel model, ExpressionSyntax node )
	{
		ExpressionSyntax call = node is ConditionalAccessExpressionSyntax one ? one.WhenNotNull : node;

		return model.GetSymbolInfo( call ).Symbol is IMethodSymbol { ReturnsVoid: true };
	}
}
