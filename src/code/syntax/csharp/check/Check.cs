// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Check goes through each node of a file, and gives it to the rules.

===============================================================================
*/

using System;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Check
{
	public static void Read( Report report )
	{
		Walk nodes = report.Job.Nodes;

		Debug.Assert( report.Request.Mode == "check", report.Request.Mode );
		nodes.Start( report.Model.SyntaxTree.GetRoot() );
		while ( nodes.TryNext( out SyntaxNode? node ) )
		{
			FileUses.Read( node, report );
			CodeRules.Read( node, report );
			ObjectRules.Read( node, report );
			AdapterRules.Read( node, report );
			ResultRules.Read( node, report );
			StateRules.ReadCall( node, report );
			ReadAdded( node, report );
			if ( node is TypeDeclarationSyntax type )
			{
				TypeRules.Read( type, report );
			}
			if ( Places.IsFunction( node ) && Places.GetBody( node ) is SyntaxNode body )
			{
				Assertions.Read( node, body, report );
			}
		}
	}

	private static void ReadAdded( SyntaxNode node, Report report )
	{
		foreach ( Action<SyntaxNode, Report> rule in Added.Rules )
		{
			rule( node, report );
		}
	}
}
