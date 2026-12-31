// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	TypeRules checks D1, D8, D16 and AV1702 on each type.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class TypeRules
{
	public static void Read( TypeDeclarationSyntax node, Report report )
	{
		INamedTypeSymbol type = report.Model.GetDeclaredSymbol( node )!;

		Debug.Assert( type is not null, "the compiler knows each type" );
		if ( type.TypeKind == TypeKind.Struct && !type.IsRecord && !type.IsRefLikeType )
		{
			DataRules.Read( node, type, report );
			return;
		}
		if ( Kinds.Find( type, report ) == Kind.None )
		{
			report.Add( "D1 '{name}' is none of the kinds of type of rule D1", node, type.Name );
		}
		AdapterRules.ReadType( node, type, report );
		foreach ( MemberDeclarationSyntax member in node.Members )
		{
			ReadMember( member, report );
			ReadFilled( member, report );
		}
	}

	private static void ReadFilled( MemberDeclarationSyntax member, Report report )
	{
		if ( member is PropertyDeclarationSyntax place && report.Model.GetDeclaredSymbol( place ) is IPropertySymbol one
			&& Outside.IsFilled( one, report.Request ) )
		{
			report.Answer.Rows.Add( new Row( report.Path, "filled", report.GetLine( place.Identifier ) ) );
		}
	}

	private static bool IsShouted( string name )
	{
		foreach ( char one in name )
		{
			if ( char.IsLower( one ) )
			{
				return false;
			}
		}
		return name.Length > 1;
	}

	private static bool CanChange( MemberDeclarationSyntax member )
	{
		if ( member is PropertyDeclarationSyntax { AccessorList: AccessorListSyntax list } )
		{
			return list.Accessors.Any( SyntaxKind.SetAccessorDeclaration );
		}
		return member is FieldDeclarationSyntax && !member.Modifiers.Any( SyntaxKind.ReadOnlyKeyword )
			&& !member.Modifiers.Any( SyntaxKind.ConstKeyword );
	}

	private static void ReadMember( MemberDeclarationSyntax member, Report report )
	{
		Debug.Assert( member.Parent is TypeDeclarationSyntax, "a member is in a type" );
		if ( member is FieldDeclarationSyntax field && member.Modifiers.Any( SyntaxKind.ConstKeyword ) )
		{
			foreach ( VariableDeclaratorSyntax one in field.Declaration.Variables )
			{
				if ( IsShouted( one.Identifier.Text ) )
				{
					report.Add( "AV1702 the constant '{name}' is not in PascalCase", one, one.Identifier.Text );
				}
			}
		}
		if ( member.Modifiers.Any( SyntaxKind.StaticKeyword ) && CanChange( member ) )
		{
			report.Add( "D8 a static value that can change", member );
		}
		if ( member.Modifiers.Any( SyntaxKind.VirtualKeyword ) || member.Modifiers.Any( SyntaxKind.AbstractKeyword ) )
		{
			report.Add( "D16 a virtual or an abstract member", member );
		}
	}
}
