// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	LayerUses lists which file uses which, and which one uses an engine. The tool
	layers compares the first with [check] layers.


===============================================================================
*/

using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class LayerUses
{
	public static void Read( SyntaxNode root, Report report, Answer answer )
	{
		string path = report.Model.SyntaxTree.FilePath;
		HashSet<string> found = [];
		bool isOutside = false;

		foreach ( SimpleNameSyntax node in root.DescendantNodes().OfType<SimpleNameSyntax>() )
		{
			ISymbol? symbol = report.Model.GetSymbolInfo( node ).Symbol;
			INamedTypeSymbol? type = symbol as INamedTypeSymbol ?? symbol?.ContainingType;
			isOutside |= Outside.Has( symbol, report.Request );
			string? other = type?.Locations.FirstOrDefault()?.SourceTree?.FilePath;

			if ( other is not null && other != path && found.Add( other ) )
			{
				answer.Uses.Add( new Use( path, other ) );
			}
		}
		if ( isOutside )
		{
			answer.Engine.Add( path );
		}
	}
}
