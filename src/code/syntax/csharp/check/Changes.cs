// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Changes tells what changes a value.

	IsChange  The code itself sets a value.
	CanClear  The object can change after the constructor. A collection that can
	          has the function Clear, and one that is frozen does not have it.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Changes
{
	public static bool IsChange( SyntaxNode node )
	{
		return node is AssignmentExpressionSyntax || node.IsKind( SyntaxKind.PreIncrementExpression )
			|| node.IsKind( SyntaxKind.PostIncrementExpression ) || node.IsKind( SyntaxKind.PreDecrementExpression )
			|| node.IsKind( SyntaxKind.PostDecrementExpression );
	}

	public static bool CanClear( ITypeSymbol? type )
	{
		if ( type is null || type.ContainingNamespace?.Name is "Immutable" or "Frozen" )
		{
			return false;
		}
		Debug.Assert( type.TypeKind != TypeKind.Error, "the compiler knows each type" );
		for ( ITypeSymbol? one = type; one is not null; one = one.BaseType )
		{
			if ( HasClear( one ) )
			{
				return true;
			}
		}
		foreach ( INamedTypeSymbol one in type.TypeKind == TypeKind.Interface ? type.AllInterfaces : [] )
		{
			if ( HasClear( one ) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool HasClear( ITypeSymbol type )
	{
		foreach ( ISymbol one in type.GetMembers( "Clear" ) )
		{
			if ( one is IMethodSymbol { IsStatic: false, DeclaredAccessibility: Accessibility.Public } )
			{
				return true;
			}
		}
		return false;
	}
}
