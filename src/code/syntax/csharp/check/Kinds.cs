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

using System.Diagnostics;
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
		Kind found = Kind.Fixed;

		Debug.Assert( type.BaseType is not null, "each class has a base" );
		if ( type.BaseType.SpecialType != SpecialType.System_Object )
		{
			return Places.IsOurs( type.BaseType ) ? Kind.None : Kind.Derived;
		}
		foreach ( ISymbol member in type.GetMembers() )
		{
			if ( member is IFieldSymbol { IsStatic: false } field )
			{
				if ( IsStore( field.Type, report.Request ) )
				{
					return Kind.Table;
				}
				found = found == Kind.Work || !IsFixed( field, type, report ) ? Kind.Work : found;
			}
		}
		return found;
	}

	private static bool IsFixed( IFieldSymbol field, INamedTypeSymbol type, Report report )
	{
		if ( field.IsReadOnly || field is not { IsImplicitlyDeclared: true, AssociatedSymbol: null } )
		{
			return field.IsReadOnly;
		}
		foreach ( SyntaxReference one in type.DeclaringSyntaxReferences )
		{
			if ( HasSet( one.GetSyntax(), report ) )
			{
				return false;
			}
		}
		return true;
	}

	private static bool HasSet( SyntaxNode type, Report report )
	{
		report.Job.Parts.Start( type );
		while ( report.Job.Parts.TryNext( out SyntaxNode? node ) )
		{
			if ( SetsParameter( node, report ) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool SetsParameter( SyntaxNode node, Report report )
	{
		SyntaxNode? target = GetTarget( node );

		return target is not null && report.Model.Compilation.GetSemanticModel( node.SyntaxTree )
			.GetSymbolInfo( target ).Symbol is IParameterSymbol
		{
			ContainingSymbol: IMethodSymbol { MethodKind: MethodKind.Constructor }
		};
	}

	public static SyntaxNode? GetTarget( SyntaxNode node )
	{
		return node switch
		{
			AssignmentExpressionSyntax one => one.Left,
			PrefixUnaryExpressionSyntax one when Changes.IsChange( one ) => one.Operand,
			PostfixUnaryExpressionSyntax one when Changes.IsChange( one ) => one.Operand,
			ArgumentSyntax one when Sides.FindOwner( one ) is not null => one.Expression,
			ArgumentSyntax one when !one.RefKindKeyword.IsKind( SyntaxKind.None ) => one.Expression,
			RefExpressionSyntax one => one.Expression,
			_ => null,
		};
	}

	private static bool IsStore( ITypeSymbol type, Request request )
	{
		return type is IArrayTypeSymbol || Outside.Has( type, request )
			|| (type.SpecialType != SpecialType.System_String && type.AllInterfaces.Any( static one
				=> one.SpecialType == SpecialType.System_Collections_IEnumerable ));
	}

	public static bool HoldsWork( ITypeSymbol? type, Report report )
	{
		report.Job.Types.Read( type );
		foreach ( INamedTypeSymbol one in report.Job.Types.Found )
		{
			if ( Places.IsOurs( one ) && Find( one, report ) == Kind.Work )
			{
				return true;
			}
		}
		return false;
	}
}
