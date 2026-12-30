// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	TableRules checks the tables and their rows: Data in code.md.

	ReadField  A structure of ours in a collection of a field is a row, also one
	           that never changes.
	ReadChain  A loop goes from an object to the next one of the same type.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class TableRules
{
	private const int Most = 64;

	public static void ReadField( IFieldSymbol field, Code code )
	{
		if ( Places.GetSyntax( field.AssociatedSymbol ?? field ) is not SyntaxNode place )
		{
			return;
		}
		AddRows( field.Type, code );
		if ( HasAddress( field.Type, code.GetReport( place ) ) )
		{
			code.Add( "data '{name}' leads to addresses of rows: keep the rows in 1 table", place,
				(field.AssociatedSymbol ?? field).Name );
		}
		if ( DataRules.IsRow( field.ContainingType ) )
		{
			Answer.Add( code.Rows, field.ContainingType.OriginalDefinition );
		}
	}

	public static void ReadLocal( SyntaxNode node, Code code )
	{
		if ( node is VariableDeclaratorSyntax or ParameterSyntax )
		{
			AddRows( code.GetDeclared( node ) switch
			{
				ILocalSymbol one => one.Type,
				IParameterSymbol one => one.Type,
				_ => null,
			}, code );
		}
	}

	private static void AddRows( ITypeSymbol? type, Code code )
	{
		AddRow( (type as IArrayTypeSymbol)?.ElementType, code );
		if ( IsCollection( type ) && type is INamedTypeSymbol table )
		{
			foreach ( ITypeSymbol one in table.TypeArguments )
			{
				AddRow( one, code );
			}
		}
	}

	private static void AddRow( ITypeSymbol? type, Code code )
	{
		if ( type is INamedTypeSymbol { TypeKind: TypeKind.Struct } row && Places.IsOurs( row ) )
		{
			Answer.Add( code.Rows, row.OriginalDefinition );
		}
	}

	private static bool IsCollection( ITypeSymbol? type )
	{
		return type is { Name: "Span" or "ReadOnlySpan" } || (Blocks.HasItems( type ) && !Places.IsOurs( type ));
	}

	private static bool HasAddress( ITypeSymbol type, Report report )
	{
		if ( type is IArrayTypeSymbol array )
		{
			return IsAddress( array.ElementType, report );
		}
		if ( IsCollection( type ) && type is INamedTypeSymbol table )
		{
			foreach ( ITypeSymbol one in table.TypeArguments )
			{
				if ( IsAddress( one, report ) )
				{
					return true;
				}
			}
		}
		return false;
	}

	private static bool IsAddress( ITypeSymbol type, Report report )
	{
		if ( type is INamedTypeSymbol { TypeKind: TypeKind.Class } one && Places.IsOurs( type ) )
		{
			return Kinds.Find( one, report ) != Kind.Derived;
		}
		return Blocks.HasItems( type ) && HasOurs( type );
	}

	private static bool HasOurs( ITypeSymbol type )
	{
		if ( type is INamedTypeSymbol named )
		{
			foreach ( ITypeSymbol one in named.TypeArguments )
			{
				if ( Places.IsOurs( one ) )
				{
					return true;
				}
			}
		}
		return type is IArrayTypeSymbol array && Places.IsOurs( array.ElementType );
	}

	public static void ReadRow( INamedTypeSymbol row, Code code )
	{
		SyntaxNode place = Places.GetSyntax( row )!;
		int flags = 0;

		Debug.Assert( row.TypeKind == TypeKind.Struct, "a row is a structure" );
		foreach ( ISymbol member in row.GetMembers() )
		{
			if ( member is IFieldSymbol { IsStatic: false } field )
			{
				flags += field.Type.SpecialType == SpecialType.System_Boolean ? 1 : 0;
				ReadOwned( field, place, code );
			}
		}
		if ( flags > 1 )
		{
			code.Add( "data a row with {count} flags, and 1 is the most", place, flags );
		}
	}

	private static void ReadOwned( IFieldSymbol field, SyntaxNode place, Code code )
	{
		if ( Blocks.HasItems( field.Type ) && field.Type.IsReferenceType )
		{
			code.Add( "data '{name}' is memory that 1 row owns: keep a range of 1 store", place,
				(field.AssociatedSymbol ?? field).Name );
		}
	}

	public static void ReadSize( RowSize row, Code code )
	{
		if ( row.Size > Most )
		{
			code.Add( "data a row of {count} bytes, and 64 is the most", Places.GetSyntax( row.Type )!, row.Size );
		}
	}

	public static void ReadChain( SyntaxNode node, Code code )
	{
		if ( node is AssignmentExpressionSyntax { RawKind: (int)SyntaxKind.SimpleAssignmentExpression } set
			&& code.GetSymbol( set.Right ) is IFieldSymbol or IPropertySymbol
			&& code.GetSymbol( set.Right ) is ISymbol next
			&& Places.GetSyntax( next ) is SyntaxNode place && Turns.GetLoop( set, code ) is not null
			&& SymbolEqualityComparer.Default.Equals( code.GetGiven( set.Right ), next.ContainingType ) )
		{
			code.Add( "data '{name}' leads to addresses of rows: keep the rows in 1 table", place, next.Name );
		}
	}
}
