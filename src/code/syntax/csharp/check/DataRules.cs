// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	DataRules checks D2 on the structures that hold the data of a row. TableRules
	checks what is true for each row of each table.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class DataRules
{
	public static bool IsRow( ITypeSymbol? type )
	{
		return type is { TypeKind: TypeKind.Struct, IsRecord: false } && Places.IsOurs( type );
	}

	public static void Read( TypeDeclarationSyntax node, INamedTypeSymbol type, Report report )
	{
		foreach ( MemberDeclarationSyntax member in node.Members )
		{
			if ( member is not FieldDeclarationSyntax )
			{
				report.Add( "D2 a data struct holds only fields", member );
			}
		}
		foreach ( ISymbol member in type.GetMembers() )
		{
			if ( member is IFieldSymbol { IsConst: false } field )
			{
				CheckField( field, report );
			}
		}
	}

	private static void CheckField( IFieldSymbol field, Report report )
	{
		SyntaxNode place = field.DeclaringSyntaxReferences[0].GetSyntax();

		if ( field.DeclaredAccessibility != Accessibility.Public )
		{
			report.Add( "D2 the field '{name}' is not public", place, field.Name );
		}
		if ( !field.Type.IsUnmanagedType )
		{
			report.Add( "D2 the field '{name}' holds a reference", place, field.Name );
		}
	}
}
