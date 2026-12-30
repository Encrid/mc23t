// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Sizes gives the bytes of a type, with the gaps between its fields.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Sizes
{
	private static readonly Dictionary<SpecialType, int> Known = new()
	{
		[SpecialType.System_Boolean] = 1,
		[SpecialType.System_Byte] = 1,
		[SpecialType.System_SByte] = 1,
		[SpecialType.System_Char] = 2,
		[SpecialType.System_Int16] = 2,
		[SpecialType.System_UInt16] = 2,
		[SpecialType.System_Int32] = 4,
		[SpecialType.System_UInt32] = 4,
		[SpecialType.System_Single] = 4,
		[SpecialType.System_Decimal] = 16,
	};

	public static (int Size, int Align) GetSize( ITypeSymbol type )
	{
		int size = 0;
		int widest = 1;

		if ( type is INamedTypeSymbol { EnumUnderlyingType: { } under } )
		{
			return GetSize( under );
		}
		if ( type.SpecialType != SpecialType.None || type.IsReferenceType || type.TypeKind == TypeKind.TypeParameter )
		{
			int known = Known.GetValueOrDefault( type.SpecialType, 8 );

			return (known, Math.Min( known, 8 ));
		}
		foreach ( IFieldSymbol field in type.GetMembers().OfType<IFieldSymbol>().Where( one => !one.IsStatic ) )
		{
			(int inner, int align) = GetSize( field.Type );
			size = Pad( size, align ) + inner;
			widest = Math.Max( widest, align );
		}
		return (Math.Max( Pad( size, widest ), 1 ), widest);
	}

	private static int Pad( int size, int align )
	{
		return (size + align - 1) / align * align;
	}
}
