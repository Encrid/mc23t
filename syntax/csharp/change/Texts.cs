// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Texts makes a node from a text.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Texts
{
	public static ExpressionSyntax Read( string text, SyntaxNode old )
	{
		return SyntaxFactory.ParseExpression( text ).WithTriviaFrom( old );
	}

	public static StatementSyntax ReadStatement( string text, SyntaxNode old )
	{
		return SyntaxFactory.ParseStatement( text ).WithTriviaFrom( old );
	}

	public static SwitchLabelSyntax ReadLabel( string text, SyntaxNode old )
	{
		StatementSyntax whole = SyntaxFactory.ParseStatement( $"switch ( 0 ) {{ {text} break; }}" );

		return ((SwitchStatementSyntax)whole).Sections[0].Labels[0].WithTriviaFrom( old );
	}

	public static WhenClauseSyntax JoinWhen( WhenClauseSyntax? old, string hit )
	{
		string text = old is null ? hit : $"({old.Condition.WithoutTrivia()}) && {hit}";

		return SyntaxFactory.WhenClause( SyntaxFactory.ParseExpression( text + " " ) )
			.WithWhenKeyword( SyntaxFactory.Token( SyntaxKind.WhenKeyword )
				.WithLeadingTrivia( SyntaxFactory.Space ).WithTrailingTrivia( SyntaxFactory.Space ) );
	}
}
