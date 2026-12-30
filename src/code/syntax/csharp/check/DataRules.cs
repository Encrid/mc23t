// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	DataRules checks D2, D3 and D11 on the rows of data.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class DataRules
{
	public static bool IsRow( ITypeSymbol? type )
	{
		return type is { TypeKind: TypeKind.Struct, IsRecord: false } && type.Locations.Any( one => one.IsInSource );
	}

	public static void Read( TypeDeclarationSyntax node, INamedTypeSymbol type, Report report )
	{
		int most = report.Request.Limits["row"];
		int size = Sizes.GetSize( type ).Size;

		foreach ( MemberDeclarationSyntax member in node.Members.Where( one => one is not FieldDeclarationSyntax ) )
		{
			report.Add( "D2", member, "a data struct holds only fields" );
		}
		foreach ( IFieldSymbol field in type.GetMembers().OfType<IFieldSymbol>().Where( one => !one.IsConst ) )
		{
			CheckField( field, report );
		}
		if ( size > most )
		{
			report.Add( "D3", node, $"'{type.Name}' has {size} bytes, and {most} is the most" );
		}
	}

	private static void CheckField( IFieldSymbol field, Report report )
	{
		SyntaxNode place = field.DeclaringSyntaxReferences[0].GetSyntax();

		if ( field.DeclaredAccessibility != Accessibility.Public )
		{
			report.Add( "D2", place, $"the field '{field.Name}' is not public" );
		}
		if ( !field.Type.IsUnmanagedType )
		{
			report.Add( "D2", place, $"the field '{field.Name}' holds a reference" );
		}
		if ( field.Type.SpecialType == SpecialType.System_Boolean )
		{
			report.Add( "D11", place, $"the field '{field.Name}' is a bool" );
		}
	}
}
