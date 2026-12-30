// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Threads finds the start of a thread, for D14. Only the framework starts one.


===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Threads
{
	private const string Task = "System.Threading.Tasks.Task";

	public static void Read( SyntaxNode node, Report report )
	{
		if ( node is InvocationExpressionSyntax or BaseObjectCreationExpressionSyntax
			&& IsStart( report.Model.GetSymbolInfo( node ).Symbol )
			&& !report.IsIn( report.Request.Framework ) )
		{
			report.Add( "D14", node, "the start of a thread outside of the framework" );
		}
	}

	private static bool IsStart( ISymbol? symbol )
	{
		string owner = symbol?.ContainingType?.ToDisplayString() ?? "";

		return owner switch
		{
			"System.Threading.Thread" => symbol is IMethodSymbol { MethodKind: MethodKind.Constructor },
			"System.Threading.ThreadPool" => symbol!.Name.Contains( "Queue", StringComparison.Ordinal ),
			"System.Threading.Tasks.Parallel" => true,
			Task => symbol!.Name == "Run",
			_ => symbol?.Name == "StartNew" && owner.StartsWith( Task + "Factory", StringComparison.Ordinal ),
		};
	}
}
