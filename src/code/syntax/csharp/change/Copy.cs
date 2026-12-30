// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Copy writes the changed copy of a file, and the rows of what it changed.

	GetKind     What a test counts at a place. A constant has no branch, since the
	            compiler takes 1 way.
	IsMeasured  The place is in the body of a function.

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
		report.Answer.Copies.Add( new Copied( report.Path, report.Answer.Written.Length ) );
	}

	private static void Number( SyntaxNode root, Report report )
	{
		Draft draft = report.Job.Draft;

		report.Job.Parts.Start( root );
		while ( report.Job.Parts.TryNext( out SyntaxNode? one ) )
		{
			string kind = GetKind( one );

			if ( kind.Length > 0 )
			{
				LinePosition at = root.SyntaxTree.GetLineSpan( one.Span ).StartLinePosition;

				draft.Numbers[one] = 2 * draft.Numbers.Count;
				report.Answer.Rows.Add( new Row( report.Path, kind, at.Line + 1 ) { Col = at.Character + 1 } );
			}
		}
		Debug.Assert( draft.Numbers.Count <= report.Answer.Rows.Count, "each branch has a row" );
	}

	private static string GetKind( SyntaxNode node )
	{
		if ( Places.GetBody( node ) is not null )
		{
			return "function";
		}
		if ( !(Places.IsCondition( node ) || IsCase( node ) || IsValue( node )) || !IsMeasured( node ) )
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
			ConditionalAccessExpressionSyntax one => one.Expression == node && !Calls.IsBound( one.Expression ),
			_ => false,
		};
	}

	private static bool IsMeasured( SyntaxNode node )
	{
		bool isInside = false;

		for ( SyntaxNode? one = node; one is not null; one = one.Parent )
		{
			if ( one is LocalDeclarationStatementSyntax { IsConst: true } )
			{
				return false;
			}
			isInside |= Places.IsFunction( one ) && Places.GetBody( one )?.Span.Contains( node.Span ) == true;
		}
		return isInside;
	}
}
