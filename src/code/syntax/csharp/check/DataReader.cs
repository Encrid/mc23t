// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	DataReader gives all files to the rules of the data, and finds each function
	that calls itself.

	Read        The files go through 3 walks: the functions and the blocks, the
	            calls, and the rules that need both.
	DataReader  It takes memory.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public sealed class DataReader( Code code, Layouts layouts )
{
	private readonly Ways _ways = new( code );

	public void Read()
	{
		foreach ( SyntaxTree tree in code.Trees )
		{
			FindFunctions( tree );
		}
		foreach ( SyntaxTree tree in code.Trees )
		{
			FindCalls( tree );
		}
		code.Graph.Spread();
		foreach ( SyntaxTree tree in code.Trees )
		{
			ReadFile( tree );
		}
		BlockRules.ReadStarts( _ways, code );
		Debug.Assert( _ways.Starts.Count == 0, "each block has an end" );
		ReadRows();
		ReadRounds();
	}

	private void FindFunctions( SyntaxTree tree )
	{
		code.Nodes.Start( tree.GetRoot() );
		while ( code.Nodes.TryNext( out SyntaxNode? node ) )
		{
			if ( Places.IsFunction( node ) && Places.GetBody( node ) is not null )
			{
				code.Graph.Add( code.GetDeclared( node ), node );
			}
			if ( Blocks.IsNew( node, code ) && !Turns.IsAtEnd( node, code ) )
			{
				Answer.Add( code.New, node );
			}
		}
	}

	private void FindCalls( SyntaxTree tree )
	{
		code.Nodes.Start( tree.GetRoot() );
		while ( code.Nodes.TryNext( out SyntaxNode? node ) )
		{
			ISymbol? from = GetOwner( node );

			code.Graph.AddCall( from, code.GetSymbol( node ), node );
			if ( code.New.Contains( node ) )
			{
				code.Graph.Mark( from );
			}
		}
	}

	private ISymbol? GetOwner( SyntaxNode node )
	{
		return Places.FindFunction( node ) is SyntaxNode function ? code.GetDeclared( function ) : null;
	}

	private void ReadFile( SyntaxTree tree )
	{
		code.Nodes.Start( tree.GetRoot() );
		while ( code.Nodes.TryNext( out SyntaxNode? node ) )
		{
			LoopRules.Read( node, code );
			TableRules.ReadChain( node, code );
			TableRules.ReadLocal( node, code );
			BlockRules.Read( node, _ways, code );
			ReadFields( node );
		}
	}

	private void ReadFields( SyntaxNode node )
	{
		if ( node is TypeDeclarationSyntax && code.GetDeclared( node ) is INamedTypeSymbol type )
		{
			foreach ( ISymbol one in type.GetMembers() )
			{
				if ( one is IFieldSymbol field )
				{
					TableRules.ReadField( field, code );
				}
			}
		}
	}

	private void ReadRows()
	{
		foreach ( INamedTypeSymbol one in code.Rows )
		{
			TableRules.ReadRow( one, code );
		}
		layouts.Read();
		foreach ( RowSize one in layouts.Rows )
		{
			if ( code.Rows.Contains( one.Type ) )
			{
				TableRules.ReadSize( one, code );
			}
		}
	}

	private void ReadRounds()
	{
		for ( int at = 0; at < code.Graph.Routines.Count; at++ )
		{
			if ( code.Graph.IsRound( at ) )
			{
				code.Add( "recursion '{name}' calls itself, directly or through other functions",
					code.Graph.Routines[at].Node, code.Graph.Routines[at].Symbol.Name );
			}
		}
	}
}
