// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	TypeRules checks D1, D8, D16 and AV1702 on each type.

===============================================================================
*/

using System;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class TypeRules
{
	public static void Read( TypeDeclarationSyntax node, Report report )
	{
		INamedTypeSymbol type = report.Model.GetDeclaredSymbol( node )!;

		if ( type.TypeKind == TypeKind.Struct && !type.IsRecord && !type.IsRefLikeType )
		{
			DataRules.Read( node, type, report );
			return;
		}
		if ( !IsKnown( type, report.Request ) )
		{
			report.Add( "D1", node, $"'{type.Name}' is none of the kinds of type of rule D1" );
		}
		foreach ( MemberDeclarationSyntax member in node.Members )
		{
			ReadMember( member, report );
			ReadFilled( member, report );
		}
	}

	private static bool IsKnown( INamedTypeSymbol type, Request request )
	{
		if ( type.IsStatic )
		{
			return true;
		}
		if ( type.TypeKind == TypeKind.Struct )
		{
			return type is { IsReadOnly: true, IsRefLikeType: false };
		}
		if ( type.TypeKind != TypeKind.Class || type.IsRecord )
		{
			return false;
		}
		if ( type.IsAbstract )
		{
			return Outside.IsIn( type, request.Wrapper ) && IsBase( type.BaseType! );
		}
		return type.IsSealed && (IsBase( type.BaseType! ) || Outside.IsIn( type.BaseType!, request.Wrapper )
			|| Outside.IsIn( type, request.Framework ) || IsNamed( type )
			|| type.GetMembers().OfType<IPropertySymbol>().Any( one => Outside.IsFilled( one, request ) ));
	}

	private static bool IsBase( INamedTypeSymbol type )
	{
		return type.SpecialType == SpecialType.None && type.Locations.Any( one => one.IsInMetadata );
	}

	private static bool IsNamed( INamedTypeSymbol type )
	{
		return type.Name.EndsWith( "Table", StringComparison.Ordinal )
			|| type.Name.EndsWith( "System", StringComparison.Ordinal );
	}

	private static void ReadFilled( MemberDeclarationSyntax member, Report report )
	{
		if ( report.Model.GetDeclaredSymbol( member ) is IPropertySymbol one
			&& Outside.IsFilled( one, report.Request ) )
		{
			report.Answer.Rows.Add( new Row( member.SyntaxTree.FilePath, "filled",
				report.GetLine( ((PropertyDeclarationSyntax)member).Identifier ) ) );
		}
	}

	private static bool IsShouted( VariableDeclaratorSyntax node )
	{
		string name = node.Identifier.Text;

		return name.Length > 1 && name.All( one => !char.IsLower( one ) );
	}

	private static void ReadMember( MemberDeclarationSyntax member, Report report )
	{
		bool fixedly = member.Modifiers.Any( SyntaxKind.ReadOnlyKeyword )
			|| member.Modifiers.Any( SyntaxKind.ConstKeyword );

		if ( member is FieldDeclarationSyntax field && member.Modifiers.Any( SyntaxKind.ConstKeyword ) )
		{
			foreach ( VariableDeclaratorSyntax one in field.Declaration.Variables.Where( IsShouted ) )
			{
				report.Add( "AV1702", one, $"the constant '{one.Identifier.Text}' is not in PascalCase" );
			}
		}
		if ( member is FieldDeclarationSyntax && member.Modifiers.Any( SyntaxKind.StaticKeyword ) && !fixedly )
		{
			report.Add( "D8", member, "a static field that can change" );
		}
		if ( member is PropertyDeclarationSyntax { AccessorList: { } list }
			&& member.Modifiers.Any( SyntaxKind.StaticKeyword )
			&& list.Accessors.Any( one => one.IsKind( SyntaxKind.SetAccessorDeclaration ) ) )
		{
			report.Add( "D8", member, "a static property that can change" );
		}
		if ( member.Modifiers.Any( SyntaxKind.VirtualKeyword ) || member.Modifiers.Any( SyntaxKind.AbstractKeyword ) )
		{
			report.Add( "D16", member, "a virtual or an abstract member" );
		}
	}
}
