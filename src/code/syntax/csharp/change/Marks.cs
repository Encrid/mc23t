// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Marks changes 1 node of a file, and keeps it on its line.

	Start  changed_copy.py puts the place of the first branch of the file here.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Marks
{
	private const string Probe = "global::Toolchain.Probe.";
	private const string Start = "C23_START";

	public static SyntaxNode? Change( SyntaxNode? node, SyntaxNode? made, Numbered file )
	{
		if ( node is null || made is null )
		{
			return made;
		}
		made = made switch
		{
			ExpressionSyntax value => Mark( node, Refusals.Wrap( (ExpressionSyntax)node,
				Resources.Wrap( (ExpressionSyntax)node, value, file.Report ), file.Report ), file ),
			ExpressionStatementSyntax line => Refusals.WrapStatement( (StatementSyntax)node,
				Resources.WrapStatement( (StatementSyntax)node, line, file.Report ), file.Report ),
			SwitchLabelSyntax or SwitchExpressionArmSyntax or CatchClauseSyntax or SwitchSectionSyntax
				=> MarkCase( node, made, file ),
			_ => made,
		};
		return Places.GetBody( node ) is null ? made : Fill( node, made, file );
	}

	private static SyntaxNode Fill( SyntaxNode node, SyntaxNode made, Numbered file )
	{
		string hit = GetHit( node, file );

		return hit.Length == 0 ? made : Bodies.Fill( node, made, block => Bodies.Start( block, hit ) );
	}

	private static string GetHit( SyntaxNode node, Numbered file )
	{
		return file.Numbers.TryGetValue( node, out int at ) ? $"{Probe}Hit( {Start} + {at + 1} ); " : "";
	}

	private static ExpressionSyntax Mark( SyntaxNode node, ExpressionSyntax made, Numbered file )
	{
		string text = made.WithoutTrivia().ToFullString();

		if ( !file.Numbers.TryGetValue( node, out int at ) )
		{
			return made;
		}
		if ( node.Parent is ConditionalAccessExpressionSyntax || node.Parent.IsKind( SyntaxKind.CoalesceExpression ) )
		{
			return Texts.Read( $"{Probe}See( {Start} + {at}, {text} )", made );
		}
		return Texts.Read( $"((({text}) && ({Probe}Hit( {Start} + {at + 1} ) || true))"
			+ $" || ({Probe}Hit( {Start} + {at} ) && false))", made );
	}

	private static SyntaxNode MarkCase( SyntaxNode node, SyntaxNode made, Numbered file )
	{
		string hit = file.Numbers.TryGetValue( node, out int at ) ? $"{Probe}Hit( {Start} + {at + 1} )" : "";

		if ( made is SwitchSectionSyntax section )
		{
			return MarkDefault( (SwitchSectionSyntax)node, section, file );
		}
		if ( hit.Length == 0 || made is DefaultSwitchLabelSyntax )
		{
			return made;
		}
		return made switch
		{
			CaseSwitchLabelSyntax one => Texts.ReadLabel( $"case ({one.Value.WithoutTrivia()}) when {hit}:", one ),
			CasePatternSwitchLabelSyntax one => one.WithWhenClause( Texts.JoinWhen( one.WhenClause, hit ) ),
			SwitchExpressionArmSyntax one => one.WithWhenClause( Texts.JoinWhen( one.WhenClause, hit ) ),
			CatchClauseSyntax one => one.WithBlock( Bodies.Start( one.Block, hit + "; " ) ),
			_ => made,
		};
	}

	private static SwitchSectionSyntax MarkDefault( SwitchSectionSyntax node, SwitchSectionSyntax made,
		Numbered file )
	{
		SwitchLabelSyntax? label = node.Labels.FirstOrDefault( one => one is DefaultSwitchLabelSyntax );

		if ( label is null || !file.Numbers.ContainsKey( label ) )
		{
			return made;
		}
		return made.WithStatements( made.Statements.Insert( 0,
			SyntaxFactory.ParseStatement( GetHit( label, file ) ) ) );
	}
}
