// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	FileUses lists which file uses which, and which one uses which library of the
	outside. The tools layers and outside_libraries read it.

	Read  A file can hold a value of a type and never write its name, for example
	      the result of a call. A comment uses nothing.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class FileUses
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( node is not ExpressionSyntax || node.IsPartOfStructuredTrivia() )
		{
			return;
		}
		if ( node is SimpleNameSyntax )
		{
			AddName( report.Model.GetSymbolInfo( node ).Symbol, report );
			return;
		}
		AddParts( report.Model.GetTypeInfo( node ).Type, report );
		AddParts( report.Model.GetTypeInfo( node ).ConvertedType, report );
	}

	private static void AddName( ISymbol? symbol, Report report )
	{
		Add( symbol as INamedTypeSymbol ?? symbol?.ContainingType, report );
	}

	private static void AddParts( ITypeSymbol? type, Report report )
	{
		report.Job.Types.Read( type );
		foreach ( INamedTypeSymbol one in report.Job.Types.Found )
		{
			Add( one, report );
		}
	}

	private static void Add( INamedTypeSymbol? type, Report report )
	{
		string path = Places.GetPath( type );

		if ( path.Length > 0 && path != report.Path )
		{
			Answer.Add( report.Answer.Uses, new Use( report.Path, path ) );
		}
		if ( type is not null && Outside.Has( type, report.Request ) && !report.Job.Types.IsPlain( type ) )
		{
			Answer.Add( report.Answer.Outside, new Use( report.Path, type.ContainingAssembly.Name ) );
		}
	}
}
