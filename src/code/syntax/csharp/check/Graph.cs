// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Graph is the calls between the functions. 1 table has the functions, and 1 has
	the calls. The numbers in them are places in these tables.

	Graph    It takes memory.
	Calls    The first call of a function. Next leads to the one after it.
	Callers  The first call of the function by others. NextCaller leads on. A
	         call from the start value of a field has no function.
	Spread   A function that calls one which takes memory takes memory too.
	IsRound  A function calls itself, also through others.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;

namespace Syntax;

public readonly record struct Routine( ISymbol Symbol, SyntaxNode Node )
{
	public int Calls { get; init; } = Graph.None;
	public int Callers { get; init; } = Graph.None;
	public bool IsTaker { get; init; }
}

public readonly record struct Edge( int To, SyntaxNode Node )
{
	public int Next { get; init; } = Graph.None;
	public int NextCaller { get; init; } = Graph.None;
}

public sealed class Graph
{
	public const int None = -1;

	private readonly Dictionary<ISymbol, int> _places = [with( SymbolEqualityComparer.Default )];
	private readonly HashSet<int> _found = [];
	private readonly Stack<int> _left = [];

	public List<Routine> Routines { get; } = [];
	public List<Edge> Edges { get; } = [];

	public int Find( ISymbol? symbol )
	{
		ISymbol? one = (symbol as IMethodSymbol)?.ReducedFrom ?? symbol;

		return one is not null && _places.TryGetValue( one.OriginalDefinition, out int at ) ? at : None;
	}

	public void Add( ISymbol? symbol, SyntaxNode node )
	{
		if ( symbol is not null && _places.TryAdd( symbol, Routines.Count ) )
		{
			if ( symbol is IMethodSymbol { AssociatedExtensionImplementation: IMethodSymbol plain } )
			{
				_places[plain] = Routines.Count;
			}
			Routines.Add( new Routine( symbol, node ) );
		}
	}

	public void AddCall( ISymbol? from, ISymbol? to, SyntaxNode node )
	{
		int called = Find( to );
		int caller = Find( from );

		if ( called == None )
		{
			return;
		}
		Debug.Assert( caller < Routines.Count, "the table has the function" );
		Edges.Add( new Edge( called, node )
		{
			Next = caller == None ? None : Routines[caller].Calls,
			NextCaller = Routines[called].Callers,
		} );
		Routines[called] = Routines[called] with { Callers = Edges.Count - 1 };
		if ( caller != None )
		{
			Routines[caller] = Routines[caller] with { Calls = Edges.Count - 1 };
		}
	}

	public void Mark( ISymbol? symbol )
	{
		int at = Find( symbol );

		if ( at != None )
		{
			Routines[at] = Routines[at] with { IsTaker = true };
		}
	}

	public bool IsTaker( ISymbol? symbol )
	{
		int at = Find( symbol );

		return at != None && Routines[at].IsTaker;
	}

	public void Spread()
	{
		bool isLeft = true;

		while ( isLeft )
		{
			isLeft = SpreadOnce();
		}
	}

	private bool SpreadOnce()
	{
		bool isFound = false;

		for ( int at = 0; at < Routines.Count; at++ )
		{
			if ( !Routines[at].IsTaker && CallsTaker( at ) )
			{
				Routines[at] = Routines[at] with { IsTaker = true };
				isFound = true;
			}
		}
		return isFound;
	}

	private bool CallsTaker( int routine )
	{
		for ( int at = Routines[routine].Calls; at != None; at = Edges[at].Next )
		{
			if ( Routines[Edges[at].To].IsTaker )
			{
				return true;
			}
		}
		return false;
	}

	public bool IsRound( int routine )
	{
		_found.Clear();
		_left.Push( routine );
		while ( _left.TryPop( out int one ) )
		{
			PushCalls( one );
		}
		return _found.Contains( routine );
	}

	private void PushCalls( int routine )
	{
		for ( int at = Routines[routine].Calls; at != None; at = Edges[at].Next )
		{
			if ( _found.Add( Edges[at].To ) )
			{
				_left.Push( Edges[at].To );
			}
		}
	}
}
