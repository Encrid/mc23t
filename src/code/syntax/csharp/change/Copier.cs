// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Copier changes the nodes of a file, and keeps each one on its line.

	Start  csharp_rewriter.py puts the place of the first branch of the file here.

===============================================================================
*/

using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public sealed class Copier( SemanticModel model, Request request, Dictionary<SyntaxNode, int> numbers )
	: CSharpSyntaxRewriter
{
	private const string Probe = "global::Toolchain.Probe.";
	private const string Start = "C23_START";
	private readonly Resources _resources = new( model, request );
	private readonly Refusals _refusals = new( model, request );

	public override SyntaxNode? Visit( SyntaxNode? node )
	{
		SyntaxNode? made = base.Visit( node );

		if ( node is null || made is null )
		{
			return made;
		}
		made = made switch
		{
			ExpressionSyntax value => Mark( node, _refusals.Wrap( (ExpressionSyntax)node,
				_resources.Wrap( (ExpressionSyntax)node, value ) ) ),
			ExpressionStatementSyntax line => _refusals.WrapStatement( (StatementSyntax)node,
				_resources.WrapStatement( (StatementSyntax)node, line ) ),
			SwitchLabelSyntax or SwitchExpressionArmSyntax or CatchClauseSyntax or SwitchSectionSyntax
				=> MarkCase( node, made ),
			_ => made,
		};
		return Places.GetBody( node ) is null ? made : Fill( node, made );
	}

	private SyntaxNode Fill( SyntaxNode node, SyntaxNode made )
	{
		string hit = GetHit( node );

		return hit.Length == 0 ? made : Bodies.Fill( node, made, block => Bodies.Start( block, hit ) );
	}

	private string GetHit( SyntaxNode node )
	{
		return numbers.TryGetValue( node, out int at ) ? $"{Probe}Hit( {Start} + {at + 1} ); " : "";
	}

	private ExpressionSyntax Mark( SyntaxNode node, ExpressionSyntax made )
	{
		string text = made.WithoutTrivia().ToFullString();

		if ( !numbers.TryGetValue( node, out int at ) )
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

	private SyntaxNode MarkCase( SyntaxNode node, SyntaxNode made )
	{
		string hit = numbers.TryGetValue( node, out int at ) ? $"{Probe}Hit( {Start} + {at + 1} )" : "";

		if ( made is SwitchSectionSyntax section )
		{
			return MarkDefault( (SwitchSectionSyntax)node, section );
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

	private SwitchSectionSyntax MarkDefault( SwitchSectionSyntax node, SwitchSectionSyntax made )
	{
		SwitchLabelSyntax? label = node.Labels.FirstOrDefault( one => one is DefaultSwitchLabelSyntax );

		if ( label is null || !numbers.ContainsKey( label ) )
		{
			return made;
		}
		return made.WithStatements( made.Statements.Insert( 0, SyntaxFactory.ParseStatement( GetHit( label ) ) ) );
	}
}
