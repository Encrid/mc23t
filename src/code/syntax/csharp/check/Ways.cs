// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Ways follows a new block to its owner.

	Ways    It takes memory.
	Starts  The places that nobody followed yet. A function gives a block to
	        its caller, so each of its calls is a new start.
	Follow  The end of the block that 1 place gives.
	Go      1 step: from an expression to the one that gets its value.
	Set     A constructor or an initializer makes the object. An object that
	        the same function made is new too.
	SetAll  A call gives a tuple, so each part of the left side can get the
	        block. A part with no reference cannot.
	Hold    A part of a tuple goes to its part of the left side. Else the tuple
	        holds it.
	Give    A function of ours can keep what it gets. A collection of others
	        does.
	Create  An object of others keeps what its constructor gets. A collection
	        makes a copy.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Operations;

namespace Syntax;

public sealed class Ways( Code code )
{
	private readonly Stack<SyntaxNode> _waiting = [];
	private readonly HashSet<SyntaxNode> _seen = [];
	private readonly HashSet<SyntaxNode> _started = [];

	public Queue<SyntaxNode> Starts { get; } = [];

	public void Start( SyntaxNode node )
	{
		if ( _started.Add( node ) )
		{
			Starts.Enqueue( node );
		}
	}

	public BlockEnd Follow( SyntaxNode start )
	{
		BlockEnd found = BlockEnd.Brief;

		_seen.Clear();
		_waiting.Push( start );
		while ( _waiting.TryPop( out SyntaxNode? one ) )
		{
			BlockEnd end = _seen.Add( one ) ? Go( one ) : BlockEnd.Brief;

			found = end > found ? end : found;
		}
		Debug.Assert( _seen.Contains( start ), "the start is a step too" );
		return found;
	}

	private BlockEnd Go( SyntaxNode node )
	{
		return node.Parent switch
		{
			_ when node is AssignmentExpressionSyntax add => Set( add.Left, add ),
			EqualsValueClauseSyntax { Parent: SyntaxNode one } => code.GetDeclared( one ) is ILocalSymbol local
				? GiveUses( local, node ) : BlockEnd.Made,
			AssignmentExpressionSyntax one when one.Right == node => SetAll( one ),
			ArgumentSyntax { Parent: TupleExpressionSyntax one } => Hold( node, one ),
			ArgumentSyntax one => Give( one ),
			ReturnStatementSyntax or ArrowExpressionClauseSyntax or LambdaExpressionSyntax => Return( node ),
			MemberAccessExpressionSyntax one when one.Name == node => Pass( one ),
			MemberBindingExpressionSyntax one => Pass( one ),
			InvocationExpressionSyntax one when one.Expression == node => Pass( one ),
			ConditionalAccessExpressionSyntax one when one.WhenNotNull == node => Pass( one ),
			ConditionalExpressionSyntax one when one.Condition != node => Pass( one ),
			BinaryExpressionSyntax one when one.IsKind( SyntaxKind.CoalesceExpression ) => Pass( one ),
			ExpressionElementSyntax or SwitchExpressionArmSyntax => Pass( node.Parent.Parent ),
			InitializerExpressionSyntax or ParenthesizedExpressionSyntax or CastExpressionSyntax
				or PostfixUnaryExpressionSyntax or BaseObjectCreationExpressionSyntax or WithExpressionSyntax
				or ArrayCreationExpressionSyntax or ImplicitArrayCreationExpressionSyntax => Pass( node.Parent ),
			_ => BlockEnd.Brief,
		};
	}

	private BlockEnd Pass( SyntaxNode? node )
	{
		if ( node is not null )
		{
			_waiting.Push( node );
		}
		return BlockEnd.Brief;
	}

	private BlockEnd GiveUses( ISymbol symbol, SyntaxNode place )
	{
		code.Parts.Start( Places.FindFunction( place ) ?? place.FirstAncestorOrSelf<MemberDeclarationSyntax>()
			?? place );
		while ( code.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( one is IdentifierNameSyntax
				&& SymbolEqualityComparer.Default.Equals( code.GetSymbol( one ), symbol ) )
			{
				_waiting.Push( one );
			}
		}
		return BlockEnd.Brief;
	}

	private BlockEnd Hold( SyntaxNode node, TupleExpressionSyntax tuple )
	{
		return node is ExpressionSyntax value && Sides.FindTarget( value ) is SyntaxNode target
			&& Sides.FindOwner( target ) is AssignmentExpressionSyntax set ? Set( target, set ) : Pass( tuple );
	}

	private BlockEnd SetAll( AssignmentExpressionSyntax node )
	{
		BlockEnd found = BlockEnd.Brief;

		code.Uses.Start( node.Left );
		while ( code.Uses.TryNext( out SyntaxNode? one ) )
		{
			if ( Sides.IsTarget( one ) && (one == node.Left || HasReference( one )) )
			{
				BlockEnd end = Set( one, node );

				found = end > found ? end : found;
			}
		}
		return found;
	}

	private bool HasReference( SyntaxNode target )
	{
		ITypeSymbol? type = target is ExpressionSyntax ? code.GetGiven( target )
			: (code.GetDeclared( target ) as ILocalSymbol)?.Type;

		return type is { IsReferenceType: true };
	}

	private BlockEnd Set( SyntaxNode target, AssignmentExpressionSyntax node )
	{
		ISymbol? to = target is ExpressionSyntax ? code.GetSymbol( target ) : code.GetDeclared( target );

		if ( node.Parent is InitializerExpressionSyntax { Parent: SyntaxNode made } )
		{
			return Pass( made );
		}
		if ( to is ILocalSymbol or IParameterSymbol { RefKind: RefKind.None } )
		{
			return GiveUses( to, node );
		}
		return to is IParameterSymbol || IsMaker( Places.FindFunction( node ) ) || IsNewHere( target )
			? BlockEnd.Made : BlockEnd.Late;
	}

	private static bool IsMaker( SyntaxNode? function )
	{
		return function is ConstructorDeclarationSyntax
			or AccessorDeclarationSyntax { RawKind: (int)SyntaxKind.InitAccessorDeclaration };
	}

	private bool IsNewHere( SyntaxNode node )
	{
		ExpressionSyntax? owner = node switch
		{
			MemberAccessExpressionSyntax one => one.Expression,
			ElementAccessExpressionSyntax one => one.Expression,
			_ => null,
		};

		return owner is not null && code.GetSymbol( owner ) is ILocalSymbol local
			&& Sides.FindStart( Places.GetSyntax( local ) ) is ExpressionSyntax value && code.New.Contains( value );
	}

	private BlockEnd Give( ArgumentSyntax node )
	{
		SyntaxNode? call = node.Parent?.Parent;

		if ( call is BaseObjectCreationExpressionSyntax or null )
		{
			return Create( call );
		}
		if ( code.Graph.Find( code.GetSymbol( call ) ) is int at && at != Graph.None
			&& code.GetModel( node ).GetOperation( node ) is IArgumentOperation { Parameter: IParameterSymbol to } )
		{
			return GiveUses( to.OriginalDefinition, code.Graph.Routines[at].Node );
		}
		return call is InvocationExpressionSyntax { Expression: MemberAccessExpressionSyntax one }
			&& Blocks.HasItems( code.GetGiven( one.Expression ) )
			&& one.Name.Identifier.Text is "Add" or "TryAdd" or "Push" or "Enqueue" or "Insert" or "GetOrAdd"
				or "AddRange" ? Keep( one.Expression ) : BlockEnd.Brief;
	}

	private BlockEnd Create( SyntaxNode? node )
	{
		return node is not null && (Blocks.IsBlock( code.GetGiven( node ) )
			|| code.GetGiven( node ) is not { IsReferenceType: true }) ? Pass( node ) : BlockEnd.Made;
	}

	private BlockEnd Keep( ExpressionSyntax owner )
	{
		return code.GetSymbol( owner ) is ILocalSymbol local ? GiveUses( local, owner ) : BlockEnd.Late;
	}

	private BlockEnd Return( SyntaxNode node )
	{
		SyntaxNode? owner = node.FirstAncestorOrSelf<SyntaxNode>( static one => one is LambdaExpressionSyntax
			|| Places.IsFunction( one ) );
		int at = owner is null or LambdaExpressionSyntax ? Graph.None : code.Graph.Find( code.GetDeclared( owner ) );

		if ( owner is LambdaExpressionSyntax )
		{
			return Pass( owner.Parent?.Parent?.Parent is InvocationExpressionSyntax call ? call : owner );
		}
		for ( int one = at == Graph.None ? at : code.Graph.Routines[at].Callers; one != Graph.None;
			one = code.Graph.Edges[one].NextCaller )
		{
			Start( code.Graph.Edges[one].Node );
		}
		return BlockEnd.Made;
	}
}
