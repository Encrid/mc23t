// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Kinds tells the kind of a type from its form.

	Table    It holds a collection, or an object of a library.
	Fixed    No field changes after the constructor. The compiler makes a field
	         from a parameter of the class. It is fixed if no code sets it.
	Work     The state of 1 piece of work. ObjectRules checks where it lives.
	Derived  Its base is not in the code of the project.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Kinds
{
	public static Kind Find( INamedTypeSymbol type, Report report )
	{
		if ( type.TypeKind == TypeKind.Struct && !type.IsRefLikeType )
		{
			return !type.IsRecord ? Kind.Row : type.IsReadOnly ? Kind.Value : Kind.None;
		}
		if ( type.IsStatic )
		{
			return Kind.Rules;
		}
		return type is { TypeKind: TypeKind.Class, IsRecord: false, IsSealed: true } ? FindOfClass( type, report )
			: Kind.None;
	}

	private static Kind FindOfClass( INamedTypeSymbol type, Report report )
	{
		IFieldSymbol[] fields = [.. type.GetMembers().OfType<IFieldSymbol>().Where( one => !one.IsStatic )];

		if ( type.BaseType!.SpecialType != SpecialType.System_Object )
		{
			return type.BaseType.Locations.Any( one => one.IsInMetadata ) ? Kind.Derived : Kind.None;
		}
		if ( fields.Any( one => IsStore( one.Type, report.Request ) ) )
		{
			return Kind.Table;
		}
		return fields.All( one => IsFixed( one, type, report ) ) ? Kind.Fixed : Kind.Work;
	}

	private static bool IsFixed( IFieldSymbol field, INamedTypeSymbol type, Report report )
	{
		return field.IsReadOnly || (field is { IsImplicitlyDeclared: true, AssociatedSymbol: null }
			&& !type.DeclaringSyntaxReferences.SelectMany( one => one.GetSyntax().DescendantNodes() )
				.Any( node => SetsParameter( node, report ) ));
	}

	private static bool SetsParameter( SyntaxNode node, Report report )
	{
		SyntaxNode? target = node switch
		{
			AssignmentExpressionSyntax one => one.Left,
			PrefixUnaryExpressionSyntax one when Assertions.IsChange( one ) => one.Operand,
			PostfixUnaryExpressionSyntax one when Assertions.IsChange( one ) => one.Operand,
			ArgumentSyntax one when !one.RefKindKeyword.IsKind( SyntaxKind.None ) => one.Expression,
			RefExpressionSyntax one => one.Expression,
			_ => null,
		};
		SemanticModel model = report.Model.Compilation.GetSemanticModel( node.SyntaxTree );

		return target is not null && model.GetSymbolInfo( target ).Symbol is IParameterSymbol
		{
			ContainingSymbol: IMethodSymbol { MethodKind: MethodKind.Constructor }
		};
	}

	private static bool IsStore( ITypeSymbol type, Request request )
	{
		return type is IArrayTypeSymbol || Outside.Has( type, request )
			|| (type.SpecialType != SpecialType.System_String && type.AllInterfaces.Any( one
				=> one.SpecialType == SpecialType.System_Collections_IEnumerable ));
	}

	public static bool HoldsWork( ITypeSymbol? type, Report report )
	{
		return Outside.GetParts( type ).Exists( one => one.Locations.Any( place => place.IsInSource )
			&& Find( one, report ) == Kind.Work );
	}
}
