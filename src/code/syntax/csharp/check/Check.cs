// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Check goes through each node of a file, and gives it to the rules.

===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Check
{
	public static void Read( SemanticModel model, Request request, Answer answer )
	{
		SyntaxNode root = model.SyntaxTree.GetRoot();
		Report report = new( model, request, answer );

		LayerUses.Read( root, report, answer );

		foreach ( SyntaxNode node in root.DescendantNodes( descendIntoTrivia: true ) )
		{
			CodeRules.Read( node, report );
			Threads.Read( node, report );
			Array.ForEach( Added.Rules, rule => rule( node, report ) );
			if ( !report.IsIn( request.Wrapper ) )
			{
				OutsideRules.Read( node, report );
			}
			if ( node is TypeDeclarationSyntax type )
			{
				TypeRules.Read( type, report );
			}
			if ( Places.IsFunction( node ) && Places.GetBody( node ) is not null )
			{
				Assertions.Read( node, report );
			}
		}
	}
}
