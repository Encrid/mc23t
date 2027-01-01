// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Blocks tells which types are a block of memory, and where the code takes one.

	IsBlock      A text, an array, each type of others with items, and a buffer
	             that grows.
	IsNew        `new` of a class takes a block, also of a class of ours. The other
	             forms take one with no `new` in the text.
	IsGiven      A function of others gives a block. A function whose result has
	             the type of an item gives an item that exists. A function that
	             gives its own buffer back takes none, but a list gives a new one.
	IsGathered   The arguments become an array.
	IsJoined     A text of parts. If a different type takes the parts, the code
	             makes no text.
	IsHolding    A function with no name holds a variable from outside of it, or
	             a function belongs to an object: each turn makes a new one.
	IsBoxed      A structure is given as an object.
	IsStepped    A loop over a type that is an interface: its steps are an object.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace Syntax;

public static class Blocks
{
	public static bool IsBlock( ITypeSymbol? type )
	{
		if ( type is not { IsReferenceType: true } || Places.IsOurs( type ) || type.TypeKind == TypeKind.Error )
		{
			return false;
		}
		return type.SpecialType == SpecialType.System_String || HasItems( type )
			|| type is { Name: "StringBuilder" or "MemoryStream", ContainingNamespace.Name: "Text" or "IO" };
	}

	public static bool HasItems( ITypeSymbol? type )
	{
		if ( type is IArrayTypeSymbol || type?.SpecialType == SpecialType.System_Collections_IEnumerable )
		{
			return true;
		}
		foreach ( INamedTypeSymbol one in type?.AllInterfaces ?? [] )
		{
			if ( one.SpecialType == SpecialType.System_Collections_IEnumerable )
			{
				return type?.SpecialType != SpecialType.System_String;
			}
		}
		return false;
	}

	public static bool IsNew( SyntaxNode node, Code code )
	{
		if ( node is not (ExpressionSyntax or CommonForEachStatementSyntax or InitializerExpressionSyntax) )
		{
			return false;
		}
		return IsBoxed( node, code ) || node switch
		{
			BaseObjectCreationExpressionSyntax => code.GetGiven( node ) is { IsReferenceType: true },
			ArrayCreationExpressionSyntax or ImplicitArrayCreationExpressionSyntax => true,
			InitializerExpressionSyntax { Parent: EqualsValueClauseSyntax } => true,
			CollectionExpressionSyntax one => IsBlock( code.GetWanted( node ) )
				&& (one.Elements.Count > 0 || code.GetWanted( node ) is not IArrayTypeSymbol),
			WithExpressionSyntax => code.GetGiven( node ) is { IsReferenceType: true },
			InterpolatedStringExpressionSyntax or BinaryExpressionSyntax => IsJoined( node, code ),
			AssignmentExpressionSyntax one => one.IsKind( SyntaxKind.AddAssignmentExpression )
				&& code.GetGiven( node )?.SpecialType == SpecialType.System_String,
			InvocationExpressionSyntax one => IsGiven( one, code ) || IsGathered( one, code ),
			ElementAccessExpressionSyntax one => IsCut( one, code ),
			CommonForEachStatementSyntax one => IsStepped( one, code ),
			AnonymousFunctionExpressionSyntax one => IsHolding( one, code ),
			_ => IsLent( node, code ),
		};
	}

	private static bool IsGiven( InvocationExpressionSyntax node, Code code )
	{
		return code.GetSymbol( node ) is IMethodSymbol { MethodKind: not MethodKind.DelegateInvoke } one
			&& !Places.IsOurs( one ) && IsBlock( one.ReturnType )
			&& one.OriginalDefinition.ReturnType is not ITypeParameterSymbol
			&& (one.ReturnType.SpecialType == SpecialType.System_String || HasItems( one.ReturnType )
				|| !SymbolEqualityComparer.Default.Equals( one.ReturnType, one.ContainingType ));
	}

	private static bool IsGathered( InvocationExpressionSyntax node, Code code )
	{
		if ( code.GetModel( node ).GetOperation( node ) is IInvocationOperation call )
		{
			foreach ( IArgumentOperation one in call.Arguments )
			{
				if ( one is { ArgumentKind: ArgumentKind.ParamArray, Value: IArrayCreationOperation made }
					&& made.Initializer is { ElementValues.IsEmpty: false } )
				{
					return true;
				}
			}
		}
		return false;
	}

	private static bool IsJoined( SyntaxNode node, Code code )
	{
		return code.GetGiven( node )?.SpecialType == SpecialType.System_String
			&& code.GetWanted( node ) is { SpecialType: SpecialType.System_String or SpecialType.System_Object }
			&& !code.GetModel( node ).GetConstantValue( node ).HasValue
			&& (node is not BinaryExpressionSyntax
				|| (node.IsKind( SyntaxKind.AddExpression ) && !node.Parent.IsKind( SyntaxKind.AddExpression )));
	}

	private static bool IsCut( ElementAccessExpressionSyntax node, Code code )
	{
		return node.ArgumentList.Arguments.Count == 1
			&& code.GetGiven( node.ArgumentList.Arguments[0].Expression ) is { Name: "Range" }
			&& IsBlock( code.GetGiven( node.Expression ) );
	}

	private static bool IsStepped( CommonForEachStatementSyntax node, Code code )
	{
		return code.GetModel( node ).GetForEachStatementInfo( node ).GetEnumeratorMethod is IMethodSymbol steps
			&& steps.ReturnType.IsReferenceType && code.GetGiven( node.Expression ) is not (IArrayTypeSymbol
				or { SpecialType: SpecialType.System_String });
	}

	private static bool IsHolding( AnonymousFunctionExpressionSyntax node, Code code )
	{
		if ( node.Modifiers.Any( SyntaxKind.StaticKeyword )
			|| code.GetModel( node ).AnalyzeDataFlow( node ) is not DataFlowAnalysis flow )
		{
			return false;
		}
		foreach ( ISymbol one in flow.Captured )
		{
			if ( IsFromOutside( one, node ) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsFromOutside( ISymbol symbol, SyntaxNode node )
	{
		return Places.GetSyntax( symbol ) is not SyntaxNode place || place.SyntaxTree != node.SyntaxTree
			|| !node.Span.Contains( place.Span );
	}

	private static bool IsLent( SyntaxNode node, Code code )
	{
		return code.GetWanted( node ) is { TypeKind: TypeKind.Delegate } && code.GetGiven( node ) is null
			&& node is SimpleNameSyntax or MemberAccessExpressionSyntax
			&& code.GetSymbol( node ) is IMethodSymbol { IsStatic: false };
	}

	private static bool IsBoxed( SyntaxNode node, Code code )
	{
		return node is ExpressionSyntax value && code.GetModel( node ).GetConversion( value ).IsBoxing;
	}
}
