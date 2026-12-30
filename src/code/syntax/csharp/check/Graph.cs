// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Graph finds a function that calls itself, also through others.

	Trim  Removes what is in no circle. Few functions are left, so the walk from
	      each of them costs little.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public readonly record struct Routine( SyntaxNode Node, HashSet<ISymbol> Calls );

public static class Graph
{
	public static void Read( Dictionary<SyntaxTree, SemanticModel> models, Request request, Answer answer )
	{
		Dictionary<ISymbol, Routine> functions = [with( SymbolEqualityComparer.Default )];

		foreach ( (SyntaxTree tree, SemanticModel model) in models )
		{
			Collect( tree.GetRoot(), model, functions );
		}
		foreach ( (ISymbol symbol, Routine one) in Trim( functions ).Where( pair
			=> Reach( [pair.Key], functions, _ => true ).Contains( pair.Key ) ) )
		{
			new Report( models[one.Node.SyntaxTree], request, answer ).Add( "recursion", one.Node,
				$"'{symbol.Name}' calls itself, directly or through other functions" );
		}
	}

	private static Dictionary<ISymbol, Routine> Trim( Dictionary<ISymbol, Routine> functions )
	{
		Dictionary<ISymbol, Routine> left = new( functions, SymbolEqualityComparer.Default );
		int before = 0;

		while ( before != left.Count )
		{
			before = left.Count;
			left = new( left.Where( pair => pair.Value.Calls.Any( left.ContainsKey ) ),
				SymbolEqualityComparer.Default );
		}
		return left;
	}

	public static void Collect( SyntaxNode root, SemanticModel model, Dictionary<ISymbol, Routine> functions )
	{
		foreach ( SyntaxNode node in root.DescendantNodes().Where( one => Places.GetBody( one ) is not null ) )
		{
			ISymbol? symbol = node is AccessorDeclarationSyntax
				? model.GetDeclaredSymbol( node.Parent!.Parent! ) : model.GetDeclaredSymbol( node );

			if ( symbol is null )
			{
				continue;
			}
			if ( functions.TryGetValue( symbol, out Routine known ) )
			{
				known.Calls.UnionWith( GetCalls( node, model ) );
			}
			else
			{
				functions[symbol] = new Routine( node, GetCalls( node, model ) );
			}
		}
	}

	private static HashSet<ISymbol> GetCalls( SyntaxNode node, SemanticModel model )
	{
		IEnumerable<ISymbol> called = Places.GetBody( node )!.DescendantNodes()
			.Where( one => one is SimpleNameSyntax or BaseObjectCreationExpressionSyntax )
			.Select( one => model.GetSymbolInfo( one ).Symbol ).OfType<ISymbol>()
			.Where( one => one is IMethodSymbol or IPropertySymbol ).Select( one => one.OriginalDefinition );

		return new HashSet<ISymbol>( called, SymbolEqualityComparer.Default );
	}

	public static HashSet<ISymbol> Reach( IEnumerable<ISymbol> first, Dictionary<ISymbol, Routine> functions,
		Func<ISymbol, bool> passes )
	{
		HashSet<ISymbol> found = [with( SymbolEqualityComparer.Default )];
		List<ISymbol> waiting = [.. first];

		for ( int at = 0; at < waiting.Count; at++ )
		{
			if ( passes( waiting[at] ) && functions.TryGetValue( waiting[at], out Routine known ) )
			{
				waiting.AddRange( known.Calls.Where( found.Add ) );
			}
		}
		return found;
	}
}
