// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	RowRules checks D7: no code changes a copy of a row.

	IsStored   The value is a row that stays in its place, so a variable is a copy
	           of it. The value can choose between more rows: `?:`, `switch`.
	GetTop     The last value that this one becomes with no change.
	IsSame     This form gives the value that it gets. A `with` that changes no
	           field does it too, so it is no new row.
	IsInPlace  A name with `ref` or `in` is a second name of the place. A field is
	           a place if its object is one.
	GetHolder  The object of a field in a field.
	FindAsked  A pattern can give a name to what it reads, and that is a copy too.
	           One that reads a list gives a name to a row of it. One that reads a
	           property reads no place.
	FindOwner  The variable that holds the changed field.
	IsPart     A part of a left side takes a row, or the value of a tuple that
	           stays in its place.
	IsWhole    Another value gives its parts with a function, and a result is no
	           copy. A loop over a dictionary gets such parts.
	GetValue   The whole right side for a part of a left side, or the value itself.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class RowRules
{
	private const string Copied = "D7 the variable is a copy of the row: name the row with 'ref', "
		+ "copy only the field that you need, or make the new row with 'with'";

	public static void Read( SyntaxNode node, Report report )
	{
		if ( (node is ForEachStatementSyntax { Type: not RefTypeSyntax } loop
			&& DataRules.IsRow( report.Model.GetForEachStatementInfo( loop ).ElementType ))
			|| (Sides.FindOwner( node ) is ForEachVariableStatementSyntax parts && TakesRow( node, report )
				&& IsWhole( report.Model.GetForEachStatementInfo( parts ).ElementType )) )
		{
			report.Add( "D7 the loop copies each row: write 'ref' or 'ref readonly'", node );
		}
		if ( (FindCopied( node, report ) is ExpressionSyntax value && IsStored( value, report ))
			|| (node is SingleVariableDesignationSyntax name && IsNamed( name, report )) || IsPart( node, report ) )
		{
			report.Add( Copied, node );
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
		return DataRules.IsRow( report.Model.GetTypeInfo( value ).Type ) && HasPlace( value, report );
	}

	private static bool TakesRow( SyntaxNode node, Report report )
	{
		ISymbol? symbol = node switch
		{
			SingleVariableDesignationSyntax => report.Model.GetDeclaredSymbol( node ),
			ArgumentSyntax { Expression: IdentifierNameSyntax one } => report.Model.GetSymbolInfo( one ).Symbol,
			_ => null,
		};

		return symbol is ILocalSymbol { RefKind: RefKind.None } local && DataRules.IsRow( local.Type );
	}

	private static bool IsPart( SyntaxNode node, Report report )
	{
		return Sides.FindOwner( node ) is AssignmentExpressionSyntax && TakesRow( node, report )
			&& HasPlace( node, report );
	}

	private static bool IsWhole( ITypeSymbol? type )
	{
		return type is not null && (type.IsTupleType || DataRules.IsRow( type ));
	}

	private static SyntaxNode GetValue( SyntaxNode name )
	{
		return Sides.FindOwner( name ) is AssignmentExpressionSyntax set ? set.Right : name;
	}

	private static bool HasPlace( SyntaxNode name, Report report )
	{
		SyntaxNode value = GetValue( name );

		report.Job.Parts.Start( value );
		while ( report.Job.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one is ExpressionSyntax && GetTop( one, name, report ) == value && IsInPlace( one, report )
				&& (value.Parent is not AssignmentExpressionSyntax || IsWhole( report.Model.GetTypeInfo( one ).Type )) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsSame( SyntaxNode node, Report report )
	{
		return node is ParenthesizedExpressionSyntax or CheckedExpressionSyntax
			or WithExpressionSyntax { Initializer.Expressions.Count: 0 }
			|| node.IsKind( SyntaxKind.SuppressNullableWarningExpression )
			|| (node is CastExpressionSyntax cast
				&& SymbolEqualityComparer.Default.Equals( report.Model.GetTypeInfo( cast ).Type,
					report.Model.GetTypeInfo( cast.Expression ).Type ));
	}

	private static SyntaxNode GetTop( SyntaxNode node, SyntaxNode name, Report report )
	{
		SyntaxNode last = GetValue( name );

		while ( node != last && node.Parent is SyntaxNode outer && (IsSame( outer, report )
			|| (outer is ConditionalExpressionSyntax choice && choice.Condition != node)
			|| (outer is SwitchExpressionArmSyntax way && way.Expression == node)
			|| (outer is ArgumentSyntax part && Sides.IsFor( part, name ))
			|| node is SwitchExpressionArmSyntax or ArgumentSyntax) )
		{
			node = outer;
		}
		return node;
	}

	private static bool IsStruct( SyntaxNode node, Report report )
	{
		return report.Model.GetSymbolInfo( node ).Symbol
			is IFieldSymbol { IsStatic: false, IsConst: false, ContainingType.IsReferenceType: false };
	}

	private static SyntaxNode GetHolder( SyntaxNode node, Report report )
	{
		while ( node is MemberAccessExpressionSyntax one && IsStruct( node, report ) )
		{
			node = one.Expression;
		}
		return node;
	}

	private static bool IsInPlace( SyntaxNode node, Report report )
	{
		SyntaxNode one = GetHolder( node, report );

		return one is ElementAccessExpressionSyntax || report.Model.GetSymbolInfo( one ).Symbol
			is IFieldSymbol { IsConst: false } or IMethodSymbol { RefKind: not RefKind.None }
				or IPropertySymbol { RefKind: not RefKind.None }
				or ILocalSymbol { RefKind: not RefKind.None } or IParameterSymbol { RefKind: not RefKind.None };
	}

	private static bool IsNamed( SingleVariableDesignationSyntax node, Report report )
	{
		return report.Model.GetDeclaredSymbol( node ) is ILocalSymbol { RefKind: RefKind.None } one
			&& DataRules.IsRow( one.Type ) && FindAsked( node, report ) is SyntaxNode asked
			&& (asked is PatternSyntax or SubpatternSyntax
				|| (asked is ExpressionSyntax value && HasPlace( value, report )));
	}

	private static IFieldSymbol? FindField( SubpatternSyntax node, Report report )
	{
		return node.ExpressionColon is BaseExpressionColonSyntax name
			? report.Model.GetSymbolInfo( GetHolder( name.Expression, report ) ).Symbol as IFieldSymbol : null;
	}

	private static SyntaxNode? FindAsked( SyntaxNode node, Report report )
	{
		SyntaxNode? one = node.Parent;

		while ( one is (PatternSyntax and not ListPatternSyntax) or PropertyPatternClauseSyntax or SwitchLabelSyntax
			or SwitchSectionSyntax or SwitchExpressionArmSyntax || (one is SubpatternSyntax part
			&& FindField( part, report ) is { ContainingType.IsReferenceType: false, IsStatic: false }) )
		{
			one = one.Parent;
		}
		return one switch
		{
			IsPatternExpressionSyntax test => test.Expression,
			SwitchStatementSyntax ways => ways.Expression,
			SwitchExpressionSyntax ways => ways.GoverningExpression,
			ListPatternSyntax => one,
			SubpatternSyntax last when FindField( last, report ) is not null => one,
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
