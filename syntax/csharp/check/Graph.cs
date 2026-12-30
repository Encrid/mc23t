// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Graph finds which function calls which, for D13 and D17.

	Handed   The functions that the code gives away as a value. Another piece of
	         code calls them later.
	IsStep   A system does the work of each frame. Its first functions are those
	         that it hands out, and those that no code of the project calls. An
	         engine calls a function that has a name of the engine.
	IsMaker  Only such a function takes memory. What it calls can do so too.
	Trim     Removes what is in no circle. Few functions are left, so the walk
	         from each of them costs little.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public sealed record Routine( SyntaxNode Node, HashSet<ISymbol> Calls );

public static class Graph
{
	public static void Read( Dictionary<SyntaxTree, SemanticModel> models, Request request, Answer answer )
	{
		Dictionary<ISymbol, Routine> functions = [with( SymbolEqualityComparer.Default )];
		HashSet<ISymbol> handed = [with( SymbolEqualityComparer.Default )];
		HashSet<ISymbol> framed = [with( SymbolEqualityComparer.Default )];
		Func<SyntaxNode, Report> open = node
			=> new Report( models[node.SyntaxTree], request, answer );

		foreach ( (SyntaxTree tree, SemanticModel model) in models )
		{
			Collect( tree.GetRoot(), model, functions );
			handed.UnionWith( Handed( tree.GetRoot(), model ) );
		}
		foreach ( (ISymbol symbol, Routine one) in Trim( functions ).Where( pair
			=> Reach( [pair.Key], functions, _ => true ).Contains( pair.Key ) ) )
		{
			open( one.Node ).Add( "D17", one.Node,
				$"'{symbol.Name}' calls itself, directly or through other functions" );
		}
		handed.UnionWith( functions.Keys.Except( functions.Values.SelectMany( one => one.Calls ),
			SymbolEqualityComparer.Default ).OfType<ISymbol>() );
		framed.UnionWith( functions.Keys.Where( one => IsStep( one, handed ) || IsCalled( one, request ) ) );
		framed.UnionWith( Reach( [.. framed], functions, one => !IsMaker( one ) ) );
		foreach ( (ISymbol symbol, Routine one) in functions )
		{
			if ( framed.Contains( symbol ) && !IsMaker( symbol ) )
			{
				Memory.Read( one.Node, open( one.Node ) );
			}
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

	private static IEnumerable<ISymbol> Handed( SyntaxNode root, SemanticModel model )
	{
		return root.DescendantNodes().OfType<SimpleNameSyntax>()
			.Where( one => !IsInvoked( one.Parent is MemberAccessExpressionSyntax up && up.Name == one ? up : one ) )
			.Select( one => model.GetSymbolInfo( one ).Symbol ).OfType<IMethodSymbol>()
			.Select( one => one.OriginalDefinition );
	}

	private static bool IsInvoked( ExpressionSyntax node )
	{
		return node.Parent is InvocationExpressionSyntax call && call.Expression == node;
	}

	private static bool IsStep( ISymbol symbol, HashSet<ISymbol> handed )
	{
		return handed.Contains( symbol ) && symbol.ContainingType.Name.EndsWith( "System", StringComparison.Ordinal )
			&& symbol is not IMethodSymbol { MethodKind: MethodKind.Constructor or MethodKind.StaticConstructor };
	}

	private static bool IsCalled( ISymbol symbol, Request request )
	{
		return symbol is IMethodSymbol method && (Outside.Has( method.OverriddenMethod, request )
			|| method.ContainingType.AllInterfaces.Where( one => Outside.Has( one, request ) )
				.SelectMany( one => one.GetMembers() ).Any( one => SymbolEqualityComparer.Default.Equals(
					method.ContainingType.FindImplementationForInterfaceMember( one ), method ) ));
	}

	private static bool IsMaker( ISymbol symbol )
	{
		return symbol.Name.StartsWith( "Make", StringComparison.Ordinal )
			|| symbol.Name.StartsWith( "Grow", StringComparison.Ordinal );
	}

	private static void Collect( SyntaxNode root, SemanticModel model, Dictionary<ISymbol, Routine> functions )
	{
		foreach ( SyntaxNode node in root.DescendantNodes().Where( one => Places.GetBody( one ) is not null ) )
		{
			ISymbol? symbol = node is AccessorDeclarationSyntax
				? model.GetDeclaredSymbol( node.Parent!.Parent! ) : model.GetDeclaredSymbol( node );

			if ( symbol is null )
			{
				continue;
			}
			if ( functions.TryGetValue( symbol, out Routine? known ) )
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

	private static HashSet<ISymbol> Reach( IEnumerable<ISymbol> first, Dictionary<ISymbol, Routine> functions,
		Func<ISymbol, bool> passes )
	{
		HashSet<ISymbol> found = [with( SymbolEqualityComparer.Default )];
		List<ISymbol> waiting = [.. first];

		for ( int at = 0; at < waiting.Count; at++ )
		{
			if ( passes( waiting[at] ) && functions.TryGetValue( waiting[at], out Routine? known ) )
			{
				waiting.AddRange( known.Calls.Where( found.Add ) );
			}
		}
		return found;
	}
}
