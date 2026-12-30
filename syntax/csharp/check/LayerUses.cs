// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	LayerUses lists which file uses which. The tool layers compares that with
	[check] layers.


===============================================================================
*/

using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class LayerUses
{
	public static void Read( SyntaxNode root, SemanticModel model, Answer answer )
	{
		string path = model.SyntaxTree.FilePath;
		HashSet<string> found = [];

		foreach ( SimpleNameSyntax node in root.DescendantNodes().OfType<SimpleNameSyntax>() )
		{
			ISymbol? symbol = model.GetSymbolInfo( node ).Symbol;
			INamedTypeSymbol? type = symbol as INamedTypeSymbol ?? symbol?.ContainingType;
			string? other = type?.Locations.FirstOrDefault()?.SourceTree?.FilePath;

			if ( other is not null && other != path && found.Add( other ) )
			{
				answer.Uses.Add( new Use( path, other ) );
			}
		}
	}
}
