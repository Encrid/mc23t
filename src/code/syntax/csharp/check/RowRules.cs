// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	RowRules checks D7: no code changes a copy of a row.

	IsStored   The value is a row that stays in its place, so a variable is a copy
	           of it.
	FindOwner  The variable that holds the changed field.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class RowRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( node is ForEachStatementSyntax { Type: not RefTypeSyntax } loop
			&& DataRules.IsRow( report.Model.GetForEachStatementInfo( loop ).ElementType ) )
		{
			report.Add( "D7 the loop copies each row: write 'ref' or 'ref readonly'", node );
		}
		if ( FindCopied( node, report ) is ExpressionSyntax value && IsStored( value, report ) )
		{
			report.Add( "D7 the variable is a copy of the row: write 'ref'", node );
		}
		if ( Kinds.GetTarget( node ) is ExpressionSyntax target && IsCopy( FindOwner( target ), report ) )
		{
			report.Add( "D7 the function changes its copy of the row: write 'ref'", node );
		}
	}

	private static ExpressionSyntax? FindCopied( SyntaxNode node, Report report )
	{
		return node switch
		{
			VariableDeclaratorSyntax { Initializer.Value: ExpressionSyntax one } => one,
			AssignmentExpressionSyntax one when one.IsKind( SyntaxKind.SimpleAssignmentExpression )
				&& report.Model.GetSymbolInfo( one.Left ).Symbol is ILocalSymbol { RefKind: RefKind.None } => one.Right,
			_ => null,
		};
	}

	private static bool IsStored( ExpressionSyntax value, Report report )
	{
		while ( value is ParenthesizedExpressionSyntax inner )
		{
			value = inner.Expression;
		}
		return value is not RefExpressionSyntax && DataRules.IsRow( report.Model.GetTypeInfo( value ).Type )
			&& (value is ElementAccessExpressionSyntax || report.Model.GetSymbolInfo( value ).Symbol
				is IMethodSymbol { RefKind: not RefKind.None } or IPropertySymbol { RefKind: not RefKind.None });
	}

	private static ExpressionSyntax FindOwner( ExpressionSyntax target )
	{
		while ( target is MemberAccessExpressionSyntax or ParenthesizedExpressionSyntax )
		{
			target = target is MemberAccessExpressionSyntax one ? one.Expression
				: ((ParenthesizedExpressionSyntax)target).Expression;
		}
		return target;
	}

	private static bool IsCopy( ExpressionSyntax owner, Report report )
	{
		return report.Model.GetSymbolInfo( owner ).Symbol is IParameterSymbol { RefKind: RefKind.None } one
			&& DataRules.IsRow( one.Type );
	}
}
