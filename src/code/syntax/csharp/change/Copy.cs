// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Copy writes the changed copy of a file, and the rows of what it changed.

	GetKind     What a test counts at a place. A `tree` is no branch, since nothing
	            can tell if it ran. Its row makes the report name it.
	IsValue     The code asks if the value is null.
	IsConstant  The compiler takes 1 way there, so the place has no branch. The
	            same is true for `while ( true )`, whose value the compiler knows.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Text;

namespace Syntax;

public static class Copy
{
	public static void Write( Report report )
	{
		SyntaxNode root = report.Model.SyntaxTree.GetRoot();
		Draft draft = report.Job.Draft;

		draft.Start( report.Model );
		if ( report.Request.Measured.Contains( report.Path ) )
		{
			Number( root, report );
		}
		report.Job.Copier.Visit( root );
		draft.CopyTo( root.FullSpan.End );
		Debug.Assert( report.Answer.Written.Length >= root.FullSpan.Length, report.Path );
		report.Answer.Copies.Add( new Copied( report.Path, report.Answer.Written.Length, draft.Counts ) );
	}

	private static void Number( SyntaxNode root, Report report )
	{
		Draft draft = report.Job.Draft;

		report.Job.Parts.Start( root );
		while ( report.Job.Parts.TryNext( out SyntaxNode? one ) )
		{
			string kind = Trees.IsUnproved( one, draft.Model ) ? "tree" : GetKind( one, draft );

			if ( kind.Length > 0 && kind != "tree" )
			{
				draft.Numbers[one] = 2 * draft.Numbers.Count;
			}
			if ( kind.Length > 0 )
			{
				LinePosition at = root.SyntaxTree.GetLineSpan( one.Span ).StartLinePosition;

				report.Answer.Rows.Add( new Row( report.Path, kind, at.Line + 1 ) { Col = at.Character + 1 } );
			}
		}
		Debug.Assert( draft.Numbers.Count <= report.Answer.Rows.Count, "each branch has a row" );
	}

	private static string GetKind( SyntaxNode node, Draft draft )
	{
		if ( Places.GetBody( node ) is not null || node is AnonymousFunctionExpressionSyntax )
		{
			return "function";
		}
		if ( node is SwitchStatementSyntax ways && !Labels.HasDefault( ways )
			&& !Labels.IsWhole( ways, draft.Model ) )
		{
			return "past";
		}
		if ( !(Places.IsCondition( node ) || IsCase( node ) || IsValue( node )) || IsConstant( node )
			|| draft.Model.GetConstantValue( node ).HasValue )
		{
			return "";
		}
		return Places.IsCondition( node ) ? "condition" : IsCase( node ) ? "case" : "value";
	}

	private static bool IsCase( SyntaxNode node )
	{
		return node is SwitchLabelSyntax or SwitchExpressionArmSyntax or CatchClauseSyntax;
	}

	private static bool IsValue( SyntaxNode node )
	{
		return node.Parent switch
		{
			BinaryExpressionSyntax one => one.IsKind( SyntaxKind.CoalesceExpression ) && one.Left == node,
			ConditionalAccessExpressionSyntax one => one.Expression == node,
			AssignmentExpressionSyntax one => one.IsKind( SyntaxKind.CoalesceAssignmentExpression )
				&& one.Left == node,
			_ => false,
		};
	}

	private static bool IsConstant( SyntaxNode node )
	{
		for ( SyntaxNode? one = IsCase( node ) ? node.Parent : node; one is not null; one = one.Parent )
		{
			if ( one is AttributeSyntax or ParameterSyntax or EnumMemberDeclarationSyntax or CaseSwitchLabelSyntax
				or PatternSyntax or LocalDeclarationStatementSyntax { IsConst: true }
				|| (one is FieldDeclarationSyntax field && field.Modifiers.Any( SyntaxKind.ConstKeyword )) )
			{
				return true;
			}
		}
		return false;
	}
}
