// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	TypeNames writes the whole name of a type, as the code must say it. The
	compiler gives such a name only as a new text.

	PushArray  An array of arrays has the brackets of the outer one first.
	PushNamed  The type or the namespaces around the type come before its name. A
	           type with a word of the language, such as `int`, has its name in
	           .NET.
	PushArgs   The types between `<` and `>`.
	PushName   A name that is a word of the language needs a sign before it.

===============================================================================
*/

using System.Collections.Immutable;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public static class TypeNames
{
	public static void Say( ITypeSymbol type, Draft draft )
	{
		Debug.Assert( draft.Types.Count == 0, "the last name is whole" );
		draft.Types.Push( new NamePart( "", type ) );
		while ( draft.Types.TryPop( out NamePart one ) )
		{
			draft.Say( one.Text );
			if ( one.Type is not null )
			{
				Push( one.Type, draft );
			}
		}
	}

	private static void PushText( string text, Draft draft )
	{
		draft.Types.Push( new NamePart( text, null ) );
	}

	private static void Push( ITypeSymbol type, Draft draft )
	{
		Debug.Assert( type.TypeKind != TypeKind.Error, "the compiler knows each type" );
		if ( type is IArrayTypeSymbol array )
		{
			PushArray( array, draft );
		}
		else if ( type is IPointerTypeSymbol pointer )
		{
			PushText( "*", draft );
			draft.Types.Push( new NamePart( "", pointer.PointedAtType ) );
		}
		else if ( type is IFunctionPointerTypeSymbol or { IsAnonymousType: true } )
		{
			draft.Refuse( "copy the type of `new()` has {name} in it, and no code can say that: name a type",
				type is IFunctionPointerTypeSymbol ? "a function pointer" : "a type with no name" );
		}
		else if ( type is INamedTypeSymbol named )
		{
			PushNamed( named.TupleUnderlyingType ?? named, draft );
		}
		else
		{
			PushName( type.Name, draft );
		}
	}

	private static void PushArray( IArrayTypeSymbol type, Draft draft )
	{
		int first = draft.Ranks.Count;
		ITypeSymbol item = type;

		while ( item is IArrayTypeSymbol one )
		{
			draft.Ranks.Push( one.Rank );
			item = one.ElementType;
		}
		Debug.Assert( draft.Ranks.Count > first, "an array has a rank" );
		while ( draft.Ranks.TryPop( out int rank ) )
		{
			PushRank( rank, draft );
		}
		draft.Types.Push( new NamePart( "", item ) );
	}

	private static void PushRank( int rank, Draft draft )
	{
		PushText( "]", draft );
		for ( int at = 1; at < rank; at++ )
		{
			PushText( ",", draft );
		}
		PushText( "[", draft );
	}

	private static void PushNamed( INamedTypeSymbol type, Draft draft )
	{
		Debug.Assert( type.Name.Length > 0, "Push refuses a type with no name" );
		PushArgs( type.TypeArguments, draft );
		PushName( type.Name, draft );
		if ( type.ContainingType is INamedTypeSymbol outer )
		{
			PushText( ".", draft );
			draft.Types.Push( new NamePart( "", outer ) );
			return;
		}
		for ( INamespaceSymbol? one = type.ContainingNamespace; one is { IsGlobalNamespace: false };
			one = one.ContainingNamespace )
		{
			PushText( ".", draft );
			PushName( one.Name, draft );
		}
		PushText( "global::", draft );
	}

	private static void PushArgs( ImmutableArray<ITypeSymbol> types, Draft draft )
	{
		if ( types.IsEmpty )
		{
			return;
		}
		PushText( ">", draft );
		for ( int at = types.Length - 1; at >= 0; at-- )
		{
			draft.Types.Push( new NamePart( "", types[at] ) );
			PushText( at > 0 ? ", " : "<", draft );
		}
	}

	private static void PushName( string name, Draft draft )
	{
		PushText( name, draft );
		if ( SyntaxFacts.GetKeywordKind( name ) != SyntaxKind.None )
		{
			PushText( "@", draft );
		}
	}
}
