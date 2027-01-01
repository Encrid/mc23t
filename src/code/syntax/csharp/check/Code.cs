// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Code is all files of a request, for the rules that follow a value from 1
	function to a different one.

	Code       It takes memory.
	New        The places that take a new block. A block on a path that
	           leaves the function is not there.
	Rows       The structures of ours that a table holds.
	Nodes      The walk through a file. Parts is for a walk inside of it, and
	           Uses is for one inside of that.
	Add        Only a file that the request asks for has faults.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public sealed class Code
{
	private readonly Job _job;
	private readonly Dictionary<SyntaxTree, SemanticModel> _models = [];

	public Code( CSharpCompilation whole, Request request )
	{
		_job = new( request );
		foreach ( SyntaxTree tree in whole.SyntaxTrees )
		{
			_models[tree] = whole.GetSemanticModel( tree );
		}
		Debug.Assert( Trees.Count == whole.SyntaxTrees.Length, "each file has a model" );
	}

	public Answer Answer => _job.Answer;

	public Dictionary<SyntaxTree, SemanticModel>.KeyCollection Trees => _models.Keys;
	public Graph Graph { get; } = new();
	public HashSet<SyntaxNode> New { get; } = [];
	public HashSet<INamedTypeSymbol> Rows { get; } = [with( SymbolEqualityComparer.Default )];
	public Walk Nodes => _job.Parts;
	public Walk Parts { get; } = new( isDeep: false );
	public Walk Uses { get; } = new( isDeep: false );

	public ISymbol? GetDeclared( SyntaxNode node )
	{
		ISymbol? symbol = _models[node.SyntaxTree].GetDeclaredSymbol( node );

		return (symbol as IMethodSymbol)?.AssociatedSymbol ?? symbol;
	}

	public SemanticModel GetModel( SyntaxNode node )
	{
		return _models[node.SyntaxTree];
	}

	public ISymbol? GetSymbol( SyntaxNode node )
	{
		return _models[node.SyntaxTree].GetSymbolInfo( node ).Symbol;
	}

	public ITypeSymbol? GetGiven( SyntaxNode node )
	{
		return _models[node.SyntaxTree].GetTypeInfo( node ).Type;
	}

	public ITypeSymbol? GetWanted( SyntaxNode node )
	{
		return _models[node.SyntaxTree].GetTypeInfo( node ).ConvertedType;
	}

	public Report GetReport( SyntaxNode node )
	{
		return new( _models[node.SyntaxTree], _job );
	}

	public void Add( string what, SyntaxNode node, string name )
	{
		if ( _job.Request.Written.Contains( node.SyntaxTree.FilePath ) )
		{
			GetReport( node ).Add( what, node, name );
		}
	}

	public void Add( string what, SyntaxNode node, int count )
	{
		if ( _job.Request.Written.Contains( node.SyntaxTree.FilePath ) )
		{
			GetReport( node ).Add( what, node, count );
		}
	}

	public void AddTaker( SyntaxNode node, string name )
	{
		if ( _job.Request.Written.Contains( node.SyntaxTree.FilePath ) )
		{
			Syntax.Answer.Add( _job.Answer.Takers, new Use( node.SyntaxTree.FilePath, name ) );
		}
	}
}
