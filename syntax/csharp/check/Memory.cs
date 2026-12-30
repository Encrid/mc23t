// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Memory finds the lines that take new memory: D13.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Memory
{
	public static void Read( SyntaxNode function, Report report )
	{
		foreach ( SyntaxNode node in Places.GetBody( function )!.DescendantNodes().Where( one
			=> one.Parent is not ThrowStatementSyntax and not ThrowExpressionSyntax ) )
		{
			string what = GetKind( node, report.Model );

			if ( what.Length > 0 )
			{
				string name = Places.GetName( function );

				report.Add( "D13", node, $"'{name}' runs in each frame, and {what} takes memory" );
			}
		}
	}

	private static string GetKind( SyntaxNode node, SemanticModel model )
	{
		return node switch
		{
			BaseObjectCreationExpressionSyntax when model.GetTypeInfo( node ).Type?.IsReferenceType == true
				=> "a new object",
			ArrayCreationExpressionSyntax or ImplicitArrayCreationExpressionSyntax => "a new array",
			CollectionExpressionSyntax when model.GetTypeInfo( node ).ConvertedType?.IsReferenceType == true
				=> "a new collection",
			AnonymousFunctionExpressionSyntax when model.AnalyzeDataFlow( node )?.Captured.Length > 0 => "a closure",
			QueryExpressionSyntax => "LINQ",
			InvocationExpressionSyntax when model.GetSymbolInfo( node ).Symbol
				?.ContainingType.ToDisplayString() == "System.Linq.Enumerable" => "LINQ",
			_ => "",
		};
	}
}
