// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Outside tells what comes from a library of the outside.

===============================================================================
*/

using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Outside
{
	public static bool Has( ISymbol? symbol, Request request )
	{
		return symbol?.ContainingAssembly is IAssemblySymbol library && request.Libraries.Contains( library.Name );
	}

	public static bool IsFilled( IPropertySymbol property, Request request )
	{
		if ( property.SetMethod is null )
		{
			return false;
		}
		foreach ( AttributeData one in property.GetAttributes() )
		{
			if ( IsFrom( one.AttributeClass, request ) )
			{
				return true;
			}
		}
		return false;
	}

	public static bool IsMarked( ISymbol symbol, Request request )
	{
		foreach ( AttributeData one in symbol.GetAttributes() )
		{
			if ( Has( one.AttributeClass, request ) )
			{
				return true;
			}
		}
		return false;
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
