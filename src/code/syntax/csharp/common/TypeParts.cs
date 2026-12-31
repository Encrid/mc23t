// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	TypeParts reads a type and the types in it.

	TypeParts  It takes memory.
	Found      The type of the last call of Read, and the types that it takes,
	           for example the items of a list.
	IsPlain    A structure that holds only numbers, also in the structures in
	           it.
	Start      The type is the first one that TryNext gives. The caller adds the
	           next ones, and TryNext gives each type 1 time.
	AddFields  The private fields of a structure of others are here too.

===============================================================================
*/

using System.Collections.Generic;
using System.Collections.Immutable;
using System.Diagnostics;
using System.Diagnostics.CodeAnalysis;
using Microsoft.CodeAnalysis;

namespace Syntax;

public sealed class TypeParts
{
	private readonly Stack<ITypeSymbol> _left = [];
	private readonly HashSet<ITypeSymbol> _seen = [with( SymbolEqualityComparer.Default )];

	public List<INamedTypeSymbol> Found { get; } = [];

	public void Read( ITypeSymbol? type )
	{
		Found.Clear();
		_left.Clear();
		Push( type );
		while ( _left.TryPop( out ITypeSymbol? one ) )
		{
			Push( (one as IArrayTypeSymbol)?.ElementType );
			if ( one is INamedTypeSymbol named )
			{
				Found.Add( named );
				PushAll( named.TypeArguments );
			}
		}
		Debug.Assert( type is not INamedTypeSymbol || Found.Count > 0, "a type is a part of itself" );
	}

	private void PushAll( ImmutableArray<ITypeSymbol> types )
	{
		foreach ( ITypeSymbol one in types )
		{
			Push( one );
		}
	}

	private void Push( ITypeSymbol? type )
	{
		if ( type is not null )
		{
			_left.Push( type );
		}
	}

	public void Start( ITypeSymbol type )
	{
		_left.Clear();
		_seen.Clear();
		Push( type );
	}

	public bool TryNext( [NotNullWhen( true )] out ITypeSymbol? type )
	{
		while ( _left.TryPop( out type ) )
		{
			if ( _seen.Add( type ) )
			{
				return true;
			}
		}
		return false;
	}

	public void AddItems( INamedTypeSymbol type )
	{
		PushAll( type.TypeArguments );
	}

	public void AddFields( ITypeSymbol type )
	{
		foreach ( ISymbol member in type.GetMembers() )
		{
			Push( member is IFieldSymbol { IsStatic: false } one ? one.Type : null );
		}
	}

	public bool IsPlain( ITypeSymbol type )
	{
		bool isPlain = type is { TypeKind: TypeKind.Struct, IsUnmanagedType: true };

		_left.Clear();
		_left.Push( type );
		while ( isPlain && _left.TryPop( out ITypeSymbol? one ) )
		{
			isPlain = AreFieldsPlain( one );
		}
		return isPlain;
	}

	private bool AreFieldsPlain( ITypeSymbol type )
	{
		int numbers = 0;
		int structures = 0;
		int fields = 0;

		Debug.Assert( type.TypeKind == TypeKind.Struct, "only a structure is plain" );
		foreach ( ISymbol member in type.GetMembers() )
		{
			if ( member is IFieldSymbol { IsStatic: false } one )
			{
				fields++;
				numbers += IsNumber( one.Type ) ? 1 : 0;
				structures += IsStructure( one.Type, type ) ? 1 : 0;
				Push( IsStructure( one.Type, type ) ? one.Type : null );
			}
		}
		return fields > 0 && numbers + structures == fields;
	}

	private static bool IsStructure( ITypeSymbol field, ITypeSymbol owner )
	{
		return field.TypeKind == TypeKind.Struct && !IsNumber( field )
			&& !SymbolEqualityComparer.Default.Equals( field, owner );
	}

	private static bool IsNumber( ITypeSymbol type )
	{
		return type.SpecialType is >= SpecialType.System_Boolean and <= SpecialType.System_Double
			|| type.TypeKind == TypeKind.Enum;
	}
}
