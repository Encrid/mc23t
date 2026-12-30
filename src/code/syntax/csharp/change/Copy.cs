// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Copy writes the changed copy of a file, and the rows of what it changed.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Text;

namespace Syntax;

public static class Copy
{
	public static void Write( SemanticModel model, Request request, Answer answer )
	{
		SyntaxNode root = model.SyntaxTree.GetRoot();
		string path = model.SyntaxTree.FilePath;
		string place = Path.Combine( request.Tree, path );
		Dictionary<SyntaxNode, int> numbers = [];
		SyntaxNode? copy;
		DirectoryInfo folder;

		if ( request.Measured.Contains( path ) )
		{
			numbers = Number( root, path, answer );
		}
		copy = new Copier( new Numbered( new Report( model, request, answer ), numbers ) ).Visit( root );
		Debug.Assert( copy is not null, path );
		folder = Directory.CreateDirectory( Path.GetDirectoryName( place )! );
		place = Path.Combine( folder.FullName, Path.GetFileName( place ) );
		File.WriteAllText( place, copy.ToFullString(), new UTF8Encoding( false ) );
	}

	private static Dictionary<SyntaxNode, int> Number( SyntaxNode root, string path, Answer answer )
	{
		Dictionary<SyntaxNode, int> numbers = [];

		foreach ( (SyntaxNode one, string kind) in root.DescendantNodes().Where( IsMeasured ).SelectMany( Find ) )
		{
			LinePosition at = root.SyntaxTree.GetLineSpan( one.Span ).StartLinePosition;

			if ( numbers.TryAdd( one, 2 * numbers.Count ) )
			{
				answer.Rows.Add( new Row( path, kind, at.Line + 1 ) { Col = at.Character + 1 } );
			}
		}
		return numbers;
	}

	private static bool IsMeasured( SyntaxNode node )
	{
		return Places.GetBody( node ) is not null
			|| (node.Ancestors().Any( one => Places.IsFunction( one )
				&& Places.GetBody( one )?.Span.Contains( node.Span ) == true )
			&& !node.Ancestors().Any( one => one is LocalDeclarationStatementSyntax { IsConst: true } ));
	}

	private static IEnumerable<(SyntaxNode Node, string Kind)> Find( SyntaxNode node )
	{
		IEnumerable<(SyntaxNode, string)> found = Places.GetConditions( node ).Select( one
			=> ((SyntaxNode)one, "condition") );

		Debug.Assert( IsMeasured( node ), "only a branch that is measured has a number" );
		if ( Places.GetBody( node ) is not null )
		{
			found = found.Append( (node, "function") );
		}
		if ( node is SwitchLabelSyntax or SwitchExpressionArmSyntax or CatchClauseSyntax )
		{
			found = found.Append( (node, "case") );
		}
		if ( node.IsKind( SyntaxKind.CoalesceExpression ) )
		{
			found = found.Append( (((BinaryExpressionSyntax)node).Left, "value") );
		}
		if ( node is ConditionalAccessExpressionSyntax access && !Calls.IsBound( access.Expression ) )
		{
			found = found.Append( (access.Expression, "value") );
		}
		return found;
	}
}
