// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	OutsideRules checks the part of D19 about an engine: only 1 layer uses a
	library of the outside.

	ReadValue  A layer can hold such a value and never write its type, for
	           example the result of a call.


===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class OutsideRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( node is SimpleNameSyntax name )
		{
			ReadName( name, report );
		}
		else if ( node is ExpressionSyntax value )
		{
			ReadValue( value, report );
		}
	}

	private static void ReadName( SimpleNameSyntax node, Report report )
	{
		ISymbol? symbol = report.Model.GetSymbolInfo( node ).Symbol;
		INamedTypeSymbol? type = symbol as INamedTypeSymbol ?? symbol?.ContainingType;

		if ( type is not null && IsRefused( type, report ) )
		{
			report.Add( "D19", node, $"this layer uses '{type.Name}' of a library of the outside" );
		}
	}

	private static void ReadValue( ExpressionSyntax node, Report report )
	{
		TypeInfo info = report.Model.GetTypeInfo( node );
		INamedTypeSymbol? found = Find( info.Type, report ) ?? Find( info.ConvertedType, report );

		if ( found is not null )
		{
			report.Add( "D19", node, $"this layer holds a value of '{found.Name}' of a library of the outside" );
		}
	}

	private static INamedTypeSymbol? Find( ITypeSymbol? type, Report report )
	{
		if ( type is IArrayTypeSymbol array )
		{
			return Find( array.ElementType, report );
		}
		if ( type is not INamedTypeSymbol named )
		{
			return null;
		}
		return IsRefused( named, report ) ? named
			: named.TypeArguments.Select( one => Find( one, report ) ).FirstOrDefault( one => one is not null );
	}

	private static bool IsRefused( INamedTypeSymbol type, Report report )
	{
		return Outside.Has( type, report.Request )
			&& !Outside.IsPlain( type );
	}
}
