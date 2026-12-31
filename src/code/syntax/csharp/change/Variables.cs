// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Variables tells if the code can change a value where it is. The compiler
	makes a copy of each other one before it calls a function on it.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Variables
{
	public static bool Has( ExpressionSyntax node, Draft draft )
	{
		ExpressionSyntax? one = node;

		while ( one is not null )
		{
			ISymbol? symbol = draft.Model.GetSymbolInfo( one ).Symbol;

			if ( symbol is not IFieldSymbol field )
			{
				return IsOpen( symbol ) || IsRow( one, draft );
			}
			if ( field.IsReadOnly || field.IsConst )
			{
				return false;
			}
			if ( field.IsStatic || field.ContainingType.IsReferenceType )
			{
				return true;
			}
			Debug.Assert( field.ContainingType.IsValueType, "the field of an object is a place" );
			if ( one is not MemberAccessExpressionSyntax of || of.Expression is ThisExpressionSyntax )
			{
				return draft.Model.GetEnclosingSymbol( node.SpanStart ) is IMethodSymbol { IsReadOnly: false };
			}
			one = of.Expression;
		}
		return false;
	}

	private static bool IsOpen( ISymbol? symbol )
	{
		return symbol switch
		{
			ILocalSymbol one => !one.IsUsing && (one.IsForEach ? one.RefKind == RefKind.Ref
				: one.RefKind is RefKind.None or RefKind.Ref),
			IParameterSymbol one => one.RefKind is RefKind.None or RefKind.Ref or RefKind.Out,
			IMethodSymbol one => one.RefKind == RefKind.Ref,
			IPropertySymbol one => one.RefKind == RefKind.Ref,
			_ => false,
		};
	}

	private static bool IsRow( ExpressionSyntax node, Draft draft )
	{
		return node is ElementAccessExpressionSyntax one
			&& draft.Model.GetTypeInfo( one.Expression ).Type is IArrayTypeSymbol;
	}
}
