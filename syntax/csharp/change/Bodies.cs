// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Bodies puts code at the start of a function.

===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Bodies
{
	public static BlockSyntax Start( BlockSyntax block, string text )
	{
		return text.Length == 0
			? block : block.WithStatements( block.Statements.Insert( 0, SyntaxFactory.ParseStatement( text ) ) );
	}

	public static SyntaxNode Fill( SyntaxNode node, SyntaxNode made, Func<BlockSyntax, BlockSyntax> change )
	{
		SyntaxNode? body = Places.GetBody( made );

		return Put( made, change( body as BlockSyntax ?? Open( node, (ArrowExpressionClauseSyntax)body! ) ) );
	}

	private static BlockSyntax Open( SyntaxNode node, ArrowExpressionClauseSyntax arrow )
	{
		string text = arrow.Expression.WithoutTrivia().ToFullString();
		bool gives = node switch
		{
			MethodDeclarationSyntax one => IsGiving( one.ReturnType, one.Modifiers ),
			LocalFunctionStatementSyntax one => IsGiving( one.ReturnType, one.Modifiers ),
			AccessorDeclarationSyntax one => one.IsKind( SyntaxKind.GetAccessorDeclaration ),
			ConstructorDeclarationSyntax or DestructorDeclarationSyntax => false,
			_ => true,
		};

		return (BlockSyntax)SyntaxFactory.ParseStatement(
			gives && arrow.Expression is not ThrowExpressionSyntax ? $"{{ return {text}; }}" : $"{{ {text}; }}" );
	}

	private static bool IsGiving( TypeSyntax type, SyntaxTokenList modifiers )
	{
		string text = type.ToString();

		return text != "void" && !(modifiers.Any( SyntaxKind.AsyncKeyword ) && !text.Contains( '<' ));
	}

	private static SyntaxNode Put( SyntaxNode made, BlockSyntax block )
	{
		SyntaxToken none = SyntaxFactory.MissingToken( SyntaxKind.SemicolonToken );
		AccessorListSyntax getter = SyntaxFactory.AccessorList( SyntaxFactory.SingletonList(
			SyntaxFactory.AccessorDeclaration( SyntaxKind.GetAccessorDeclaration,
				block ) ) ).WithTrailingTrivia( SyntaxFactory.LineFeed );

		return made switch
		{
			BaseMethodDeclarationSyntax one
				=> one.WithExpressionBody( null ).WithSemicolonToken( none ).WithBody( block ),
			LocalFunctionStatementSyntax one
				=> one.WithExpressionBody( null ).WithSemicolonToken( none ).WithBody( block ),
			AccessorDeclarationSyntax one
				=> one.WithExpressionBody( null ).WithSemicolonToken( none ).WithBody( block ),
			PropertyDeclarationSyntax one
				=> one.WithExpressionBody( null ).WithSemicolonToken( none ).WithAccessorList( getter ),
			IndexerDeclarationSyntax one
				=> one.WithExpressionBody( null ).WithSemicolonToken( none ).WithAccessorList( getter ),
			_ => throw new NotSupportedException( $"no body for {made.Kind()}" ),
		};
	}
}
