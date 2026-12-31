// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	StateRules checks D8: no static value can change.

	A value with `readonly` can still hold a place that changes. So each type in it
	must be known as constant, and each other one is a fault with its name.

	FindField   The compiler makes the field of a property with no body.
	FindState   The first type that can change. A structure is constant if its
	            fields are, since `readonly` keeps the structure itself.
	IsKeeper    The collection never changes, but its items can.
	IsNamed     Types of .NET that never change, and whose fields do not show it.
	IsDoor      These functions keep a value with no field, so only the call
	            shows it.
	IsKeeping   The classes of .NET that have them. A function of another class can
	            have the same name.

===============================================================================
*/

using System;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class StateRules
{
	public static void Read( MemberDeclarationSyntax member, Report report )
	{
		if ( !member.Modifiers.Any( SyntaxKind.StaticKeyword )
			|| FindField( member, report ) is not IFieldSymbol { IsConst: false } field )
		{
			return;
		}
		if ( IsSet( field ) )
		{
			report.Add( "D8 a static value that can change", member );
		}
		else if ( FindState( field.Type, report ) is ITypeSymbol type )
		{
			report.Add( "D8 a static value holds the type '{name}', and it can change: a table of constants is a "
				+ "ReadOnlySpan with `=>`, or it is frozen", member, type is IArrayTypeSymbol ? "[]" : type.Name );
		}
	}

	public static void ReadCall( SyntaxNode node, Report report )
	{
		if ( node is IdentifierNameSyntax { Identifier.Text: string name } && IsDoor( name )
			&& report.Model.GetSymbolInfo( node ).Symbol is IMethodSymbol { ContainingType: INamedTypeSymbol owner }
			&& IsKeeping( owner ) )
		{
			report.Add( "D8 '{name}' keeps a value that all other code can read", node, name );
		}
	}

	private static bool IsDoor( string name )
	{
		return name is "SetData" or "SetSwitch" or "SetEnvironmentVariable";
	}

	private static bool IsKeeping( INamedTypeSymbol owner )
	{
		INamespaceSymbol? space = owner.Name switch
		{
			"AppContext" or "AppDomain" or "Environment" => owner.ContainingNamespace,
			"Thread" => owner.ContainingNamespace.ContainingNamespace,
			_ => null,
		};

		return space is { Name: "System", ContainingNamespace.IsGlobalNamespace: true } && !Places.IsOurs( owner );
	}

	private static IFieldSymbol? FindField( MemberDeclarationSyntax member, Report report )
	{
		if ( member is FieldDeclarationSyntax one )
		{
			return report.Model.GetDeclaredSymbol( one.Declaration.Variables[0] ) as IFieldSymbol;
		}
		if ( member is not PropertyDeclarationSyntax || report.Model.GetDeclaredSymbol( member ) is not ISymbol place )
		{
			return null;
		}
		Debug.Assert( place is IPropertySymbol, "a property has no other symbol" );
		foreach ( ISymbol other in place.ContainingType.GetMembers() )
		{
			if ( other is IFieldSymbol field
				&& SymbolEqualityComparer.Default.Equals( field.AssociatedSymbol, place ) )
			{
				return field;
			}
		}
		return null;
	}

	private static bool IsSet( IFieldSymbol field )
	{
		return !field.IsReadOnly || field.AssociatedSymbol is IPropertySymbol { SetMethod: not null };
	}

	private static ITypeSymbol? FindState( ITypeSymbol type, Report report )
	{
		TypeParts parts = report.Job.Types;

		Debug.Assert( type.TypeKind != TypeKind.Error, "the compiler knows each type" );
		parts.Start( type );
		while ( parts.TryNext( out ITypeSymbol? one ) )
		{
			if ( IsConstant( one ) )
			{
				continue;
			}
			if ( one is INamedTypeSymbol kept && IsKeeper( kept ) )
			{
				parts.AddItems( kept );
			}
			else if ( one.TypeKind == TypeKind.Struct || (one is INamedTypeSymbol ours && Places.IsOurs( ours )
				&& Kinds.Find( ours, report ) == Kind.Fixed) )
			{
				parts.AddFields( one );
			}
			else
			{
				return one;
			}
		}
		return null;
	}

	private static bool IsConstant( ITypeSymbol type )
	{
		return type.TypeKind == TypeKind.Enum || type.SpecialType == SpecialType.System_String
			|| type.SpecialType is >= SpecialType.System_Boolean and <= SpecialType.System_Double
			|| (!Places.IsOurs( type ) && IsNamed( type ));
	}

	private static bool IsNamed( ITypeSymbol type )
	{
		return type.ContainingNamespace?.Name switch
		{
			"System" => type.Name is "StringComparer" or "Type" or "Uri" or "Version",
			"Text" => type.Name is "CompositeFormat",
			"RegularExpressions" => type.Name is "Regex",
			"Buffers" => type.Name is "SearchValues",
			"Numerics" => type.Name is "BigInteger",
			_ => false,
		};
	}

	private static bool IsKeeper( INamedTypeSymbol type )
	{
		return type.ContainingType is null && !Places.IsOurs( type ) && type.ContainingNamespace?.Name switch
		{
			"Immutable" => type.Name.StartsWith( "Immutable", StringComparison.Ordinal ),
			"Frozen" => type.Name.StartsWith( "Frozen", StringComparison.Ordinal ),
			_ => false,
		};
	}
}
