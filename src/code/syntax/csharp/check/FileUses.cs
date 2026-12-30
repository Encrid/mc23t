// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	FileUses lists which file uses which, and which one uses which library of the
	outside. The tools layers and outside_libraries read it.

	GetTypes  A file can hold a value of a type and never write its name, for
	          example the result of a call.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class FileUses
{
	public static void Read( SyntaxNode root, Report report, Answer answer )
	{
		string path = report.Model.SyntaxTree.FilePath;
		INamedTypeSymbol[] types = [.. root.DescendantNodes().OfType<ExpressionSyntax>()
			.SelectMany( one => GetTypes( one, report.Model ) )];
		HashSet<string> files = [.. types.Select( one => one.Locations.FirstOrDefault()?.SourceTree?.FilePath )
			.OfType<string>()];
		HashSet<string> libraries = [.. types.Where( one => Outside.Has( one, report.Request ) )
			.Where( one => !Outside.IsPlain( one ) ).Select( one => one.ContainingAssembly.Name )];

		answer.Uses.AddRange( files.Where( one => one != path ).Select( one => new Use( path, one ) ) );
		Debug.Assert( answer.Uses.TrueForAll( one => one.Path == path ), "each file has an answer of its own" );
		answer.Outside.AddRange( libraries.Select( one => new Use( path, one ) ) );
	}

	private static List<INamedTypeSymbol> GetTypes( ExpressionSyntax node, SemanticModel model )
	{
		if ( node is SimpleNameSyntax )
		{
			ISymbol? symbol = model.GetSymbolInfo( node ).Symbol;

			return (symbol as INamedTypeSymbol ?? symbol?.ContainingType) is INamedTypeSymbol one ? [one] : [];
		}

		TypeInfo info = model.GetTypeInfo( node );

		return [.. Outside.GetParts( info.Type ), .. Outside.GetParts( info.ConvertedType )];
	}
}
