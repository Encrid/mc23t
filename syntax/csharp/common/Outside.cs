// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Outside tells what comes from a library that is no part of .NET, and which
	layer can use it.

	Has       A library of [csharp] references has this symbol.
	IsPlain   A value of numbers only, for example a vector. Each layer can use it.
	IsFilled  An engine fills such a class from a file or from its editor. It
	          looks for an attribute of its own on each property.


===============================================================================
*/

using System;
using System.Collections.Generic;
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
		List<IFieldSymbol> fields = [.. type.GetMembers().OfType<IFieldSymbol>().Where( one => !one.IsStatic )];

		return type is { TypeKind: TypeKind.Struct, IsUnmanagedType: true } && fields.Count > 0
			&& fields.TrueForAll( one => IsNumber( one.Type ) || IsPlain( one.Type ) );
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

	public static bool IsIn( ISymbol symbol, string folder )
	{
		return folder.Length > 0 && symbol.Locations.FirstOrDefault()?.SourceTree?.FilePath
			.StartsWith( folder + "/", StringComparison.Ordinal ) == true;
	}
}
