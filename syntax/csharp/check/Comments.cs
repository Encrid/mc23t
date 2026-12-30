// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Comments finds each comment under the header of a file: AV2310.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public static class Comments
{
	public static void Read( SyntaxTree tree, Answer answer )
	{
		SyntaxNode root = tree.GetRoot();
		int end = GetEndOfHeader( root.GetLeadingTrivia() );

		foreach ( SyntaxTrivia one in root.DescendantTrivia().Where( one => one.SpanStart >= end && IsComment( one ) ) )
		{
			int line = tree.GetLineSpan( one.Span ).StartLinePosition.Line + 1;

			answer.Faults.Add( new Fault( tree.FilePath, line )
			{
				Rule = "AV2310",
				What = "a comment in the code",
			} );
		}
	}

	private static int GetEndOfHeader( SyntaxTriviaList first )
	{
		SyntaxTrivia block = first.FirstOrDefault( one => one.IsKind( SyntaxKind.MultiLineCommentTrivia ) );
		SyntaxTrivia notice = first.Where( one => one.IsKind( SyntaxKind.SingleLineCommentTrivia ) )
			.Take( 3 ).LastOrDefault();

		return int.Max( block.Span.End, notice.Span.End );
	}

	private static bool IsComment( SyntaxTrivia one )
	{
		return one.Kind() is SyntaxKind.SingleLineCommentTrivia or SyntaxKind.MultiLineCommentTrivia
			or SyntaxKind.SingleLineDocumentationCommentTrivia or SyntaxKind.MultiLineDocumentationCommentTrivia;
	}
}
