// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	RowRules checks D7: no code changes a copy of a row.

	IsStored   The value is a row that stays in its place, so a variable is a copy
	           of it. The value can choose between more rows: `?:`, `switch`.
	GetTop     The last value that this one becomes with no change.
	IsInPlace  A name with `ref` or `in` is a second name of the place.
	FindAsked  A pattern can give a name to what it reads, and that is a copy too.
	           One that reads a list gives a name to a row of it.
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
		if ( (FindCopied( node, report ) is ExpressionSyntax value && IsStored( value, report ))
			|| (node is SingleVariableDesignationSyntax name && IsNamed( name, report )) )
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
		if ( !DataRules.IsRow( report.Model.GetTypeInfo( value ).Type ) )
		{
			return false;
		}
		report.Job.Parts.Start( value );
		while ( report.Job.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one is ExpressionSyntax && GetTop( one, value ) == value && IsInPlace( one, report ) )
			{
				return true;
			}
		}
		return false;
	}

	private static SyntaxNode GetTop( SyntaxNode node, SyntaxNode last )
	{
		while ( node != last && node.Parent is SyntaxNode outer && (outer is ParenthesizedExpressionSyntax
			|| (outer is ConditionalExpressionSyntax choice && choice.Condition != node)
			|| (outer is SwitchExpressionArmSyntax way && way.Expression == node)
			|| node is SwitchExpressionArmSyntax) )
		{
			node = outer;
		}
		return node;
	}

	private static bool IsInPlace( SyntaxNode node, Report report )
	{
		return node is ElementAccessExpressionSyntax || report.Model.GetSymbolInfo( node ).Symbol
			is IMethodSymbol { RefKind: not RefKind.None } or IPropertySymbol { RefKind: not RefKind.None }
				or ILocalSymbol { RefKind: not RefKind.None } or IParameterSymbol { RefKind: not RefKind.None };
	}

	private static bool IsNamed( SingleVariableDesignationSyntax node, Report report )
	{
		return report.Model.GetDeclaredSymbol( node ) is ILocalSymbol { RefKind: RefKind.None } one
			&& DataRules.IsRow( one.Type ) && FindAsked( node ) is SyntaxNode asked
			&& (asked is ListPatternSyntax || (asked is ExpressionSyntax value && IsStored( value, report )));
	}

	private static SyntaxNode? FindAsked( SyntaxNode node )
	{
		SyntaxNode? one = node.Parent;

		while ( one is (PatternSyntax and not ListPatternSyntax) or SwitchLabelSyntax or SwitchSectionSyntax
			or SwitchExpressionArmSyntax )
		{
			one = one.Parent;
		}
		return one switch
		{
			IsPatternExpressionSyntax test => test.Expression,
			SwitchStatementSyntax ways => ways.Expression,
			SwitchExpressionSyntax ways => ways.GoverningExpression,
			ListPatternSyntax => one,
			_ => null,
		};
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
