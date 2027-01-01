// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	BlockRules checks who takes memory and who owns it: Data in code.md.

	Read        A loop takes a block also if a function that it calls does.
	ReadStarts  An object that is made owns each block. The start of the program
	            is 1 piece of work, and it can take blocks.
	IsObject    An object with no items can go before the function ends.
	ReadGrown   A table never grows by a number of rows.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class BlockRules
{
	public static void Read( SyntaxNode node, Ways ways, Code code )
	{
		bool isNew = code.New.Contains( node );

		Debug.Assert( !isNew || !IsResize( node, code ), "an array that grows is no new block" );
		if ( isNew )
		{
			ways.Start( node );
		}
		if ( isNew || IsResize( node, code ) )
		{
			ReadTaker( node, code );
		}
		if ( (isNew || IsTaking( node, code )) && Turns.GetLoop( node, code ) is not null )
		{
			code.Add( "data the loop takes a new block with '{name}': take 1 block before the loop", node,
				GetName( node, code ) );
		}
		ReadGrown( node, code );
	}

	private static bool IsTaking( SyntaxNode node, Code code )
	{
		return node is SimpleNameSyntax && code.GetSymbol( node ) is IMethodSymbol or IPropertySymbol
			&& code.Graph.IsTaker( code.GetSymbol( node ) ) && !Turns.IsAtEnd( node, code );
	}

	private static bool IsResize( SyntaxNode node, Code code )
	{
		return node is InvocationExpressionSyntax
			&& code.GetSymbol( node ) is { Name: "Resize", ContainingType.Name: "Array" };
	}

	private static void ReadTaker( SyntaxNode node, Code code )
	{
		SyntaxNode? function = Places.FindFunction( node );
		ISymbol? owner = function is null ? null : code.GetDeclared( function );

		if ( !IsAtStart( node ) && node.FirstAncestorOrSelf<TypeDeclarationSyntax>() is TypeDeclarationSyntax type )
		{
			code.AddTaker( node, owner is null or IMethodSymbol { MethodKind: MethodKind.Constructor }
				? type.Identifier.Text : owner.Name );
		}
	}

	private static string GetName( SyntaxNode node, Code code )
	{
		string name = node is ExpressionSyntax one ? Calls.GetName( one ) : "foreach";

		return name.Length > 0 ? name : code.GetWanted( node ) is INamedTypeSymbol type ? type.Name : "array";
	}

	public static void ReadStarts( Ways ways, Code code )
	{
		while ( ways.Starts.TryDequeue( out SyntaxNode? one ) )
		{
			BlockEnd end = ways.Follow( one );

			if ( end == BlockEnd.Brief && !IsAtStart( one ) && !IsObject( one, code ) )
			{
				code.Add( "data '{name}' takes a block for 1 call: its object owns the block, or the caller lends it",
					one, GetName( one, code ) );
			}
			if ( end == BlockEnd.Late && !IsAtStart( one ) )
			{
				code.Add( "data '{name}' gives a new block to an object that exists: take it when the object is made",
					one, GetName( one, code ) );
			}
		}
	}

	private static bool IsObject( SyntaxNode node, Code code )
	{
		ITypeSymbol? type = code.GetSymbol( node ) switch
		{
			IMethodSymbol { MethodKind: MethodKind.Constructor } one => one.ContainingType,
			IMethodSymbol { MethodKind: not MethodKind.AnonymousFunction } one => one.ReturnType,
			IPropertySymbol one => one.Type,
			_ => null,
		};

		return type is { IsReferenceType: true } && !Blocks.IsBlock( type )
			&& code.GetWanted( node ) is not { TypeKind: TypeKind.Delegate };
	}

	private static bool IsAtStart( SyntaxNode node )
	{
		return Places.FindFunction( node ) is MethodDeclarationSyntax one
			&& (one.Identifier.Text == "Main" || HasMark( one ));
	}

	private static bool HasMark( MethodDeclarationSyntax node )
	{
		foreach ( AttributeListSyntax list in node.AttributeLists )
		{
			if ( list.Attributes is [{ Name: NameSyntax name }, ..] && Calls.GetName( name ) == "ModuleInitializer" )
			{
				return true;
			}
		}
		return false;
	}

	private static void ReadGrown( SyntaxNode node, Code code )
	{
		bool isGrown = node switch
		{
			InvocationExpressionSyntax { ArgumentList.Arguments: [_, { Expression: var size }] }
				=> IsResize( node, code ) && Has( size, SyntaxKind.AddExpression, code )
				&& !Has( size, SyntaxKind.MultiplyExpression, code )
				&& !Has( size, SyntaxKind.DivideExpression, code ),
			CollectionExpressionSyntax one => Sides.FindTarget( one ) is ExpressionSyntax table
				&& IsSpread( one, table, code ),
			_ => false,
		};

		if ( isGrown )
		{
			code.Add( "data the table grows by a number of rows: give it 1.5 times its size", node, "" );
		}
	}

	private static bool Has( SyntaxNode node, SyntaxKind kind, Code code )
	{
		code.Parts.Start( node );
		while ( code.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one.IsKind( kind ) )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsSpread( CollectionExpressionSyntax node, ExpressionSyntax table, Code code )
	{
		foreach ( CollectionElementSyntax one in node.Elements )
		{
			if ( one is SpreadElementSyntax part && SymbolEqualityComparer.Default.Equals(
				code.GetSymbol( part.Expression ), code.GetSymbol( table ) ) )
			{
				return true;
			}
		}
		return false;
	}
}
