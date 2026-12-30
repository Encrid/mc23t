// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Marks writes what stands before a part of the source and after it. A branch
	gets a call of the probe in both ways.

	Open        The outer part comes first: the count of the branch, the call that
	            can fail, the resource. Close goes the other way.
	OpenCase    A value of a case gets brackets, and a condition after it.
	OpenArrow   A function with `=>` gets a body. A property gets a reader too.
	IsGiving    The function gives a value, so its body has a `return`.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Marks
{
	private const string Probe = "global::Toolchain.Probe.";
	private const string Start = "C23_START + ";

	public static void Open( SyntaxNode? node, Draft draft )
	{
		Debug.Assert( node is null || draft.IsBefore( node.Span.End ), "the walk goes forward" );
		if ( node is ArrowExpressionClauseSyntax arrow && IsNumbered( node.Parent, draft ) )
		{
			OpenArrow( arrow, draft );
		}
		if ( node is BlockSyntax block && IsNumbered( node.Parent, draft ) )
		{
			draft.CopyTo( block.OpenBraceToken.Span.End );
			SayHit( node.Parent, draft );
		}
		if ( node is StatementSyntax && node.Parent is SwitchSectionSyntax section && section.Statements[0] == node )
		{
			OpenDefault( section, draft );
		}
		if ( node is ExpressionStatementSyntax line )
		{
			Refusals.OpenLine( line, draft );
			Resources.OpenLine( line, draft );
			Refusals.DropResult( line, draft );
		}
		if ( node is ExpressionSyntax value )
		{
			OpenValue( value, draft );
		}
	}

	private static void OpenValue( ExpressionSyntax node, Draft draft )
	{
		OpenCase( node, draft );
		OpenBranch( node, draft );
		Refusals.Open( node, draft );
		Resources.Open( node, draft );
	}

	private static void CloseValue( ExpressionSyntax node, Draft draft )
	{
		Resources.Close( node, draft );
		Refusals.Close( node, draft );
		CloseBranch( node, draft );
		CloseCase( node, draft );
	}

	public static void Close( SyntaxNode? node, Draft draft )
	{
		Debug.Assert( node is null || draft.IsBefore( node.Span.End ), "the walk goes forward" );
		if ( node is ExpressionSyntax value )
		{
			CloseValue( value, draft );
		}
		if ( node is ExpressionStatementSyntax line )
		{
			Resources.CloseLine( line, draft );
			Refusals.CloseLine( line, draft );
		}
		if ( node is PatternSyntax && IsPatternAlone( node ) && IsNumbered( node.Parent, draft ) )
		{
			draft.SayAt( node.Span.End, " when " );
			SayCall( node.Parent, draft );
		}
		if ( node is ArrowExpressionClauseSyntax arrow && IsNumbered( node.Parent, draft ) )
		{
			draft.SayAt( arrow.Expression.Span.End, node.Parent is BasePropertyDeclarationSyntax ? "; } }" : "; }" );
			draft.Skip( node.Parent!.Span.End );
		}
	}

	private static bool IsNumbered( SyntaxNode? node, Draft draft )
	{
		return node is not null && draft.Numbers.ContainsKey( node );
	}

	private static void SayCall( SyntaxNode? node, Draft draft )
	{
		draft.Say( Probe + "Hit( " + Start );
		draft.Say( draft.Numbers[node!] + 1 );
		draft.Say( " )" );
	}

	private static void SayHit( SyntaxNode? node, Draft draft )
	{
		draft.Say( " " );
		SayCall( node, draft );
		draft.Say( ";" );
	}

	private static void OpenDefault( SwitchSectionSyntax section, Draft draft )
	{
		foreach ( SwitchLabelSyntax one in section.Labels )
		{
			if ( one is DefaultSwitchLabelSyntax && IsNumbered( one, draft ) )
			{
				draft.CopyTo( section.Statements[0].SpanStart );
				SayCall( one, draft );
				draft.Say( "; " );
			}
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

	private static void OpenCase( ExpressionSyntax node, Draft draft )
	{
		if ( IsNumbered( GetCase( node ), draft ) )
		{
			draft.SayAt( node.SpanStart, "(" );
		}
	}

	private static void CloseCase( ExpressionSyntax node, Draft draft )
	{
		if ( IsNumbered( GetCase( node ), draft ) )
		{
			draft.SayAt( node.Span.End, node.Parent is WhenClauseSyntax ? ") && " : ") when " );
			SayCall( GetCase( node ), draft );
		}
	}

	private static void OpenBranch( ExpressionSyntax node, Draft draft )
	{
		if ( !IsNumbered( node, draft ) )
		{
			return;
		}
		Debug.Assert( draft.Numbers[node] % 2 == 0, "each branch has 2 places" );
		if ( Places.IsCondition( node ) )
		{
			draft.SayAt( node.SpanStart, "(((" );
			return;
		}
		draft.SayAt( node.SpanStart, Probe + "See( " + Start );
		draft.Say( draft.Numbers[node] );
		draft.Say( ", " );
	}

	private static void CloseBranch( ExpressionSyntax node, Draft draft )
	{
		if ( !IsNumbered( node, draft ) )
		{
			return;
		}
		Debug.Assert( draft.Numbers[node] % 2 == 0, "each branch has 2 places" );
		if ( !Places.IsCondition( node ) )
		{
			draft.SayAt( node.Span.End, " )" );
			return;
		}
		draft.SayAt( node.Span.End, ") && (" );
		SayCall( node, draft );
		draft.Say( " || true)) || (" + Probe + "Hit( " + Start );
		draft.Say( draft.Numbers[node] );
		draft.Say( " ) && false))" );
	}

	private static void OpenArrow( ArrowExpressionClauseSyntax node, Draft draft )
	{
		draft.SayAt( node.SpanStart, node.Parent is BasePropertyDeclarationSyntax ? "{ get {" : "{" );
		SayHit( node.Parent, draft );
		if ( node.Expression is not ThrowExpressionSyntax && IsGiving( node.Parent ) )
		{
			draft.Say( " return" );
		}
		draft.Skip( node.ArrowToken.Span.End );
	}

	private static bool IsGiving( SyntaxNode? node )
	{
		return node switch
		{
			MethodDeclarationSyntax one => IsValue( one.ReturnType, one.Modifiers ),
			LocalFunctionStatementSyntax one => IsValue( one.ReturnType, one.Modifiers ),
			AccessorDeclarationSyntax one => one.IsKind( SyntaxKind.GetAccessorDeclaration ),
			ConstructorDeclarationSyntax or DestructorDeclarationSyntax => false,
			_ => true,
		};
	}

	private static bool IsValue( TypeSyntax type, SyntaxTokenList modifiers )
	{
		return type is not PredefinedTypeSyntax { Keyword.RawKind: (int)SyntaxKind.VoidKeyword }
			&& (!modifiers.Any( SyntaxKind.AsyncKeyword )
				|| type is GenericNameSyntax or QualifiedNameSyntax { Right: GenericNameSyntax }
					or AliasQualifiedNameSyntax { Name: GenericNameSyntax });
	}
}
