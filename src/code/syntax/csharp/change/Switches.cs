// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Switches counts the labels of a switch.

	OpenCase    A value of a case gets brackets, and a condition after it.
	SayLast     A switch with no `default` gets one, for the values that no label
	            has. If each value has a label, it only throws. The conditions of
	            the labels hide from the compiler that no value comes there.
	OpenWays    A `default` that stands beside other labels. A variable of the copy
	            says if one of these fits. If none does, it was `default`.
	SayLabel    Writes into that variable.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Switches
{
	public static void Open( SyntaxNode? node, Draft draft )
	{
		if ( node is SwitchStatementSyntax ways )
		{
			OpenWays( ways, draft );
		}
		if ( node is StatementSyntax && node.Parent is SwitchSectionSyntax section && section.Statements[0] == node )
		{
			OpenDefault( section, draft );
		}
	}

	public static void Close( SyntaxNode? node, Draft draft )
	{
		if ( node is PatternSyntax && IsPatternAlone( node ) && Hits.IsNumbered( node.Parent, draft ) )
		{
			draft.SayAt( node.Span.End, " when " );
			SayLabel( node.Parent!, draft );
		}
		if ( node is SwitchStatementSyntax ways )
		{
			CloseWays( ways, draft );
		}
	}

	private static void CloseWays( SwitchStatementSyntax node, Draft draft )
	{
		Debug.Assert( draft.IsBefore( node.CloseBraceToken.Span.End ), "the walk goes forward" );
		SayLast( node, draft );
		if ( Labels.HasShared( node, draft ) )
		{
			draft.SayAt( node.Span.End, " }" );
		}
	}

	private static void SayLast( SwitchStatementSyntax node, Draft draft )
	{
		bool isPast = Hits.IsNumbered( node, draft );

		if ( isPast )
		{
			draft.SayAt( node.CloseBraceToken.SpanStart, "default: " );
			Hits.SayCall( node, draft );
			draft.Say( "; break; " );
		}
		if ( !isPast && node.Sections.Count > 0 && !Labels.HasDefault( node )
			&& Hits.IsNumbered( node.Sections[0].Labels[0], draft ) )
		{
			draft.SayAt( node.CloseBraceToken.SpanStart,
				"default: throw new global::System.Diagnostics.UnreachableException(); " );
		}
	}

	private static void OpenWays( SwitchStatementSyntax node, Draft draft )
	{
		if ( !Labels.HasShared( node, draft ) )
		{
			return;
		}
		Debug.Assert( node.Sections.Count > 0, "a shared label stands in a section" );
		draft.SayAt( node.SpanStart, "{ " );
		foreach ( SwitchSectionSyntax one in node.Sections )
		{
			if ( Labels.FindShared( one, draft ) is SwitchLabelSyntax label )
			{
				draft.Say( "bool " );
				Hits.SayName( label, draft );
				draft.Say( " = false; " );
			}
		}
	}

	private static void OpenDefault( SwitchSectionSyntax node, Draft draft )
	{
		if ( Labels.FindDefault( node, draft ) is not SwitchLabelSyntax label )
		{
			return;
		}
		Debug.Assert( label.Parent == node, "the label stands in this section" );
		draft.CopyTo( node.Statements[0].SpanStart );
		if ( node.Labels.Count > 1 )
		{
			draft.Say( "if ( !" );
			Hits.SayName( label, draft );
			draft.Say( " ) " );
		}
		Hits.SayCall( label, draft );
		draft.Say( "; " );
	}

	private static void SayLabel( SyntaxNode label, Draft draft )
	{
		Hits.SayCall( label, draft );
		if ( label.Parent is SwitchSectionSyntax section
			&& Labels.FindShared( section, draft ) is SwitchLabelSyntax shared )
		{
			draft.Say( " && (" );
			Hits.SayName( shared, draft );
			draft.Say( " = true)" );
		}
	}

	private static bool IsPatternAlone( SyntaxNode node )
	{
		return node.Parent is SwitchExpressionArmSyntax { WhenClause: null }
			or CasePatternSwitchLabelSyntax { WhenClause: null };
	}

	private static SyntaxNode? GetCase( SyntaxNode node )
	{
		return node.Parent is WhenClauseSyntax ? node.Parent.Parent : node.Parent as CaseSwitchLabelSyntax;
	}

	public static void OpenCase( ExpressionSyntax node, Draft draft )
	{
		if ( Hits.IsNumbered( GetCase( node ), draft ) )
		{
			draft.SayAt( node.SpanStart, "(" );
		}
	}

	public static void CloseCase( ExpressionSyntax node, Draft draft )
	{
		if ( GetCase( node ) is SyntaxNode label && Hits.IsNumbered( label, draft ) )
		{
			draft.SayAt( node.Span.End, node.Parent is WhenClauseSyntax ? ") && " : ") when " );
			SayLabel( label, draft );
		}
	}
}
