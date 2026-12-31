// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Resources puts a count beside each thing that must be given back.

	IsTaking   An object that needs `Dispose`: the code makes it, or a function of
	           [leaks] gives it.
	IsGiving   The object is about to be disposed.
	SayHead    An object that is made with `new()` has no type for the compiler to
	           find, so the copy names it.
	GetStep    The functions of [leaks] pairs, and the functions of an event.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Resources
{
	private const string Probe = "global::Toolchain.Probe.";

	private static ITypeSymbol? GetType( ExpressionSyntax node, Draft draft )
	{
		return draft.Request.Kinds.Count == 0 || Calls.IsBound( node )
			? null : draft.Model.GetTypeInfo( node ).Type;
	}

	private static bool IsDisposable( ITypeSymbol type )
	{
		foreach ( INamedTypeSymbol one in type.AllInterfaces )
		{
			if ( one.Name is "IDisposable" or "IAsyncDisposable" && one.ContainingNamespace.Name == "System"
				&& one.ContainingNamespace.ContainingNamespace.IsGlobalNamespace )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsTaking( ExpressionSyntax node, Draft draft )
	{
		return node switch
		{
			BaseObjectCreationExpressionSyntax => GetType( node, draft ) is { IsReferenceType: true } type
				&& IsDisposable( type ),
			InvocationExpressionSyntax => draft.Request.Disposables.Contains( Calls.GetName( node ) )
				&& GetType( node, draft ) is not null,
			_ => false,
		};
	}

	private static bool IsGiving( ExpressionSyntax node, Draft draft )
	{
		return IsGiven( node ) && GetType( node, draft ) is { IsReferenceType: true };
	}

	private static void SayHead( ExpressionSyntax node, string call, Draft draft )
	{
		Debug.Assert( call is "Take" or "Give", call );
		draft.SayAt( node.SpanStart, Probe );
		draft.Say( call );
		if ( call == "Take" && node is ImplicitObjectCreationExpressionSyntax )
		{
			draft.Say( "<" );
			TypeNames.Say( GetType( node, draft )!, draft );
			draft.Say( ">" );
		}
		draft.Say( "( " );
		SayPlace( "disposable", draft );
		draft.Say( ", " );
	}

	private static void SayPlace( string kind, Draft draft )
	{
		Debug.Assert( draft.Request.Kinds.Contains( kind ), kind );
		draft.Say( "\"" );
		draft.Say( draft.Path );
		draft.Say( "\", " );
		draft.Say( draft.Request.Kinds.IndexOf( kind ) );
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		if ( IsGiving( node, draft ) )
		{
			SayHead( node, "Give", draft );
		}
		if ( IsTaking( node, draft ) )
		{
			SayHead( node, "Take", draft );
		}
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		if ( IsTaking( node, draft ) )
		{
			draft.SayAt( node.Span.End, " )" );
		}
		if ( IsGiving( node, draft ) )
		{
			draft.SayAt( node.Span.End, " )" );
		}
	}

	private static (string Kind, int Step) GetStep( ExpressionStatementSyntax node, Draft draft )
	{
		if ( draft.Request.Kinds.Count == 0 )
		{
			return ("", 0);
		}
		if ( node.Expression is AssignmentExpressionSyntax one
			&& draft.Model.GetSymbolInfo( one.Left ).Symbol is IEventSymbol )
		{
			return ("event", one.IsKind( SyntaxKind.AddAssignmentExpression ) ? 1 : -1);
		}
		return GetPair( Calls.GetName( node.Expression ), draft );
	}

	private static (string Kind, int Step) GetPair( string name, Draft draft )
	{
		foreach ( KeyValuePair<string, string> pair in draft.Request.Pairs )
		{
			if ( pair.Key == name || pair.Value == name )
			{
				return (pair.Key, pair.Key == name ? 1 : -1);
			}
		}
		return ("", 0);
	}

	public static void OpenLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( GetStep( node, draft ).Step != 0 )
		{
			draft.SayAt( node.SpanStart, "{ " );
		}
	}

	public static void CloseLine( ExpressionStatementSyntax node, Draft draft )
	{
		(string kind, int step) = GetStep( node, draft );

		if ( step == 0 )
		{
			return;
		}
		Debug.Assert( step is 1 or -1, kind );
		draft.SayAt( node.Span.End, " " + Probe + "Count( " );
		SayPlace( kind, draft );
		draft.Say( ", " );
		draft.Say( step );
		draft.Say( " ); }" );
	}

	private static bool IsGiven( ExpressionSyntax node )
	{
		return node.Parent switch
		{
			MemberAccessExpressionSyntax { Parent: InvocationExpressionSyntax } one => one.Expression == node
				&& IsDispose( one.Name )
				&& node is not (BaseExpressionSyntax or ThisExpressionSyntax),
			ConditionalAccessExpressionSyntax { WhenNotNull: InvocationExpressionSyntax call } one
				=> one.Expression == node && call.Expression is MemberBindingExpressionSyntax inner
				&& IsDispose( inner.Name ),
			UsingStatementSyntax one => one.Expression == node,
			EqualsValueClauseSyntax { Parent.Parent.Parent: UsingStatementSyntax } => true,
			EqualsValueClauseSyntax { Parent.Parent.Parent: LocalDeclarationStatementSyntax one }
				=> one.UsingKeyword.IsKind( SyntaxKind.UsingKeyword ),
			_ => false,
		};
	}

	private static bool IsDispose( SimpleNameSyntax name )
	{
		return name.Identifier.Text is "Dispose" or "DisposeAsync";
	}
}
