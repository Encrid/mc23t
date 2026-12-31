// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Labels tells which values the labels of a switch have.

	IsWhole     Each value has a label. Only the compiler knows that, since labels
	            can be patterns. So it reads the file with each way of the switch
	            ending in a `throw`. The code after the switch then needs a value
	            that no label has.
	IsShort     Each label is 1 value, and no type but `bool` has fewer than
	            Fewest. Then the compiler need not read the file again.
	HasNumbers  Each label of the section is 1 value, and it is no `bool`.
	FindShared  A `default` that stands beside other labels.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Labels
{
	private const int Fewest = 256;

	public static bool HasDefault( SwitchStatementSyntax node )
	{
		foreach ( SwitchSectionSyntax one in node.Sections )
		{
			if ( one.Labels.Any( SyntaxKind.DefaultSwitchLabel ) )
			{
				return true;
			}
		}
		return false;
	}

	public static bool IsWhole( SwitchStatementSyntax node, SemanticModel model )
	{
		if ( IsShort( node, model ) )
		{
			return false;
		}
		SyntaxTree tree = model.SyntaxTree;
		SyntaxTree changed = tree.WithRootAndOptions( tree.GetRoot().ReplaceNode( node, GetEnding( node ) ),
			tree.Options );
		SyntaxNode? same = changed.GetRoot().FindToken( node.SwitchKeyword.SpanStart ).Parent;
		ControlFlowAnalysis? flow = same is null ? null : model.Compilation.ReplaceSyntaxTree( tree, changed )
			.GetSemanticModel( changed ).AnalyzeControlFlow( same );

		Debug.Assert( flow is { Succeeded: true }, "the compiler knows where a statement ends" );
		return !flow.EndPointIsReachable;
	}

	private static bool IsShort( SwitchStatementSyntax node, SemanticModel model )
	{
		int count = 0;

		foreach ( SwitchSectionSyntax one in node.Sections )
		{
			if ( !HasNumbers( one, model ) )
			{
				return false;
			}
			count += one.Labels.Count;
		}
		return count < Fewest;
	}

	private static bool HasNumbers( SwitchSectionSyntax node, SemanticModel model )
	{
		foreach ( SwitchLabelSyntax one in node.Labels )
		{
			if ( one is not CaseSwitchLabelSyntax given
				|| model.GetConstantValue( given.Value ) is not { HasValue: true, Value: not bool } )
			{
				return false;
			}
		}
		return true;
	}

	private static SwitchStatementSyntax GetEnding( SwitchStatementSyntax node )
	{
		SyntaxList<StatementSyntax> ends = SyntaxFactory.SingletonList( SyntaxFactory.ParseStatement( "throw null;" ) );
		SyntaxList<SwitchSectionSyntax> ways = node.Sections;

		for ( int at = 0; at < ways.Count; at++ )
		{
			ways = ways.Replace( ways[at], ways[at].WithStatements( ends ) );
		}
		return node.WithSections( ways );
	}

	public static bool HasShared( SwitchStatementSyntax node, Draft draft )
	{
		foreach ( SwitchSectionSyntax one in node.Sections )
		{
			if ( FindShared( one, draft ) is not null )
			{
				return true;
			}
		}
		return false;
	}

	public static SwitchLabelSyntax? FindShared( SwitchSectionSyntax node, Draft draft )
	{
		return node.Labels.Count > 1 ? FindDefault( node, draft ) : null;
	}

	public static SwitchLabelSyntax? FindDefault( SwitchSectionSyntax node, Draft draft )
	{
		foreach ( SwitchLabelSyntax one in node.Labels )
		{
			if ( one is DefaultSwitchLabelSyntax && Hits.IsNumbered( one, draft ) )
			{
				return one;
			}
		}
		return null;
	}
}
