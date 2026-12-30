// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Outside tells what comes from a library that is no part of .NET, and that no
	artifact of the project makes.

	IsPlain   A value of numbers only, for example a vector. Each file can use it.
	GetParts  The type, and the types in its brackets.
	IsFilled  A library fills such a class from a file. It looks for an attribute
	          of its own on each property.
	IsMarked  The attribute is of the library itself, and not a class of ours
	          that derives from it.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Outside
{
	public static bool Has( ISymbol? symbol, Request request )
	{
		return symbol?.ContainingAssembly is IAssemblySymbol library && request.Libraries.Contains( library.Name );
	}

	public static bool IsPlain( ITypeSymbol type )
	{
		Stack<ITypeSymbol> left = new( [type] );
		bool isPlain = type is { TypeKind: TypeKind.Struct, IsUnmanagedType: true };

		while ( isPlain && left.TryPop( out ITypeSymbol? one ) )
		{
			List<ITypeSymbol> fields = [.. one.GetMembers().OfType<IFieldSymbol>().Where( field => !field.IsStatic )
				.Select( field => field.Type )];

			isPlain = fields.Count > 0 && fields.TrueForAll( field => IsNumber( field )
				|| (field.TypeKind == TypeKind.Struct && !SymbolEqualityComparer.Default.Equals( field, one )) );
			fields.FindAll( field => !IsNumber( field ) ).ForEach( left.Push );
		}
		return isPlain;
	}

	public static List<INamedTypeSymbol> GetParts( ITypeSymbol? type )
	{
		Stack<ITypeSymbol?> left = new( [type] );
		List<INamedTypeSymbol> found = [];

		while ( left.TryPop( out ITypeSymbol? one ) )
		{
			if ( one is IArrayTypeSymbol array )
			{
				left.Push( array.ElementType );
			}
			if ( one is INamedTypeSymbol named )
			{
				found.Add( named );
				named.TypeArguments.ToList().ForEach( left.Push );
			}
		}
		Debug.Assert( type is not INamedTypeSymbol || found.Count > 0, "a type is a part of itself" );
		return found;
	}

	private static bool IsNumber( ITypeSymbol type )
	{
		return type.SpecialType is >= SpecialType.System_Boolean and <= SpecialType.System_Double
			|| type.TypeKind == TypeKind.Enum;
	}

	public static bool IsFilled( IPropertySymbol property, Request request )
	{
		return property.SetMethod is not null
			&& property.GetAttributes().Any( one => IsFrom( one.AttributeClass, request ) );
	}

	public static bool IsMarked( ISymbol symbol, Request request )
	{
		return symbol.GetAttributes().Any( one => Has( one.AttributeClass, request ) );
	}

	private static bool IsFrom( INamedTypeSymbol? type, Request request )
	{
		for ( ; type is not null; type = type.BaseType )
		{
			if ( Has( type, request ) )
			{
				return true;
			}
		}
		return false;
	}
}
