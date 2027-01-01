// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Comments finds each comment under the header of a file: AV2310.

	GetEndOfHeader  The header is the notice of the license, which has 3 lines at
	                most, and the first block after it.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public static class Comments
{
	private const int Notice = 3;

	public static void Read( Report report )
	{
		SyntaxNode root = report.Model.SyntaxTree.GetRoot();
		int end = GetEndOfHeader( root.GetLeadingTrivia() );

		report.Job.Parts.Start( root );
		while ( report.Job.Parts.TryNext( out SyntaxNode? node ) )
		{
			ReadTokens( node, end, report );
		}
	}

	private static void ReadTokens( SyntaxNode node, int end, Report report )
	{
		foreach ( SyntaxNodeOrToken one in node.ChildNodesAndTokens() )
		{
			if ( one.IsToken )
			{
				ReadList( one.AsToken().LeadingTrivia, end, report );
				ReadList( one.AsToken().TrailingTrivia, end, report );
			}
		}
	}

	private static void ReadList( SyntaxTriviaList list, int end, Report report )
	{
		foreach ( SyntaxTrivia one in list )
		{
			if ( one.SpanStart >= end && IsComment( one ) )
			{
				report.AddAt( "AV2310 a comment in the code", one.Span );
			}
		}
	}

	private static int GetEndOfHeader( SyntaxTriviaList first )
	{
		int end = 0;
		int lines = 0;

		foreach ( SyntaxTrivia one in first )
		{
			if ( one.IsKind( SyntaxKind.MultiLineCommentTrivia ) )
			{
				return one.Span.End;
			}
			if ( one.IsKind( SyntaxKind.SingleLineCommentTrivia ) && lines < Notice )
			{
				lines++;
				end = one.Span.End;
			}
		}
		Debug.Assert( lines <= Notice, "the notice has an end" );
		return end;
	}

	private static bool IsComment( SyntaxTrivia one )
	{
		return one.Kind() is SyntaxKind.SingleLineCommentTrivia or SyntaxKind.MultiLineCommentTrivia
			or SyntaxKind.SingleLineDocumentationCommentTrivia or SyntaxKind.MultiLineDocumentationCommentTrivia;
	}
}
