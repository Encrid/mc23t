// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Resources puts a count beside each object that needs `Dispose`.

	IsTaking    The code makes the object, or a function gives a new one. That is a
	            function of .NET, or one of [leaks] disposables. A function that
	            gives a type parameter gives what it got, so it makes nothing.
	FindLent    The object that a constructor can free is the first one that has
	            `Dispose`. Each type of .NET does that.
	IsGiving    The object is about to be disposed.
	IsClose     .NET has `Close` as a second name of `Dispose`. A function of ours
	            with this name calls one of them, and that call counts.
	IsAskedFor  A type parameter has the interface only from its `where`.
	IsNeedless  A task has `Dispose`, and .NET says that nobody has to call it.
	SayCall     The name says how the probe knows the object again.
	IsPlace     `Dispose` can change a structure. So it needs the variable itself,
	            and a call around it would give a copy. The line counts it then.
	SayHead     An object that is made with `new()` has no type for the compiler to
	            find, so the copy names it.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Resources
{
	private const string Kind = "disposable";

	private static ITypeSymbol? GetType( ExpressionSyntax node, Draft draft )
	{
		return draft.Request.Kinds.Count == 0 ? null : draft.Model.GetTypeInfo( node ).Type;
	}

	private static bool IsSystem( INamespaceSymbol? space )
	{
		return space is { Name: "System", ContainingNamespace.IsGlobalNamespace: true };
	}

	private static bool IsTasks( INamespaceSymbol space )
	{
		return space is { Name: "Tasks", ContainingNamespace: { Name: "Threading" } outer }
			&& IsSystem( outer.ContainingNamespace );
	}

	public static bool IsDisposable( ITypeSymbol type )
	{
		if ( type is INamedTypeSymbol { ConstructedFrom.SpecialType: SpecialType.System_Nullable_T } held )
		{
			type = held.TypeArguments[0];
		}
		if ( type is ITypeParameterSymbol open )
		{
			return IsAskedFor( open );
		}
		return HasInterface( type ) ? !IsNeedless( type ) : type.IsRefLikeType && HasDispose( type );
	}

	private static bool HasInterface( ITypeSymbol type )
	{
		foreach ( INamedTypeSymbol one in type.AllInterfaces )
		{
			if ( IsDisposing( one ) )
			{
				return true;
			}
		}
		return type is INamedTypeSymbol self && IsDisposing( self );
	}

	private static bool IsAskedFor( ITypeParameterSymbol type )
	{
		foreach ( ITypeSymbol one in type.ConstraintTypes )
		{
			if ( HasInterface( one ) )
			{
				return true;
			}
		}
		return false;
	}

	public static IParameterSymbol? FindLent( IMethodSymbol made )
	{
		foreach ( IParameterSymbol one in made.Parameters )
		{
			if ( Resources.IsDisposable( one.Type ) )
			{
				return one;
			}
		}
		return null;
	}

	private static bool HasDispose( ITypeSymbol type )
	{
		foreach ( ISymbol one in type.GetMembers( "Dispose" ) )
		{
			if ( one is IMethodSymbol { Parameters.IsEmpty: true } )
			{
				return true;
			}
		}
		return false;
	}

	private static bool IsDisposing( INamedTypeSymbol type )
	{
		return type.Name is "IDisposable" or "IAsyncDisposable" && IsSystem( type.ContainingNamespace )
			&& !Places.IsOurs( type );
	}

	private static bool IsNeedless( ITypeSymbol type )
	{
		return type is INamedTypeSymbol { Name: "Task" } && IsTasks( type.ContainingNamespace )
			&& !Places.IsOurs( type );
	}

	public static bool IsTaking( ExpressionSyntax node, Draft draft )
	{
		return IsMaking( node, draft ) && GetType( node, draft ) is ITypeSymbol type && IsDisposable( type );
	}

	private static bool IsMaking( ExpressionSyntax node, Draft draft )
	{
		return node switch
		{
			BaseObjectCreationExpressionSyntax => true,
			AwaitExpressionSyntax { Expression: InvocationExpressionSyntax call } => IsNew( call, draft ),
			AwaitExpressionSyntax => true,
			InvocationExpressionSyntax => IsNew( node, draft ),
			_ => false,
		};
	}

	private static bool IsNew( ExpressionSyntax node, Draft draft )
	{
		if ( draft.Request.Kinds.Count == 0 || draft.Model.GetSymbolInfo( node ).Symbol is not IMethodSymbol made )
		{
			return false;
		}
		return draft.Request.Disposables.Contains( made.Name )
			|| (!Places.IsOurs( made ) && !Outside.Has( made, draft.Request )
				&& !IsOpen( made.OriginalDefinition.ReturnType ));
	}

	private static bool IsOpen( ITypeSymbol type )
	{
		return type is ITypeParameterSymbol
			|| (type is INamedTypeSymbol { Name: "Task" or "ValueTask", TypeArguments: [ITypeParameterSymbol] } one
				&& IsTasks( one.ContainingNamespace ));
	}

	private static bool IsGiving( ExpressionSyntax node, Draft draft )
	{
		return IsGiven( node, draft ) && GetType( node, draft ) is ITypeSymbol type
			&& (type is ITypeParameterSymbol || IsDisposable( type ))
			&& draft.Model.GetSymbolInfo( node ).Symbol is not ITypeSymbol;
	}

	private static void SayCall( ExpressionSyntax node, string wanted, Draft draft )
	{
		draft.Say( wanted );
		if ( wanted == "Take" && node is BaseObjectCreationExpressionSyntax )
		{
			draft.Say( "New" );
		}
		if ( GetType( node, draft )!.IsRefLikeType )
		{
			draft.Say( "Scope" );
		}
	}

	private static bool IsPlace( ExpressionSyntax node, Draft draft )
	{
		return IsReceiver( node, draft ) && !Calls.IsBound( node )
			&& GetType( node, draft ) is { IsReferenceType: false } && Variables.Has( node, draft );
	}

	private static void SayArguments( Draft draft )
	{
		Debug.Assert( draft.Request.Kinds.Contains( Kind ), Kind );
		draft.Say( "( \"" );
		draft.Say( draft.Path );
		draft.Say( "\", " );
		draft.Say( draft.Request.Kinds.IndexOf( Kind ) );
	}

	private static void SayHead( ExpressionSyntax node, string wanted, Draft draft )
	{
		if ( Calls.IsBound( node ) )
		{
			return;
		}
		Debug.Assert( wanted is "Take" or "Give", wanted );
		draft.SayAt( node.SpanStart, Hits.Probe );
		SayCall( node, wanted, draft );
		if ( wanted == "Take" && node is ImplicitObjectCreationExpressionSyntax )
		{
			draft.Say( "<" );
			TypeNames.Say( GetType( node, draft )!, draft );
			draft.Say( ">" );
		}
		SayArguments( draft );
		draft.Say( ", " );
	}

	private static void SayEnd( ExpressionSyntax node, string wanted, Draft draft )
	{
		draft.CopyTo( node.Span.End );
		if ( Calls.IsBound( node ) )
		{
			draft.Say( "." );
			SayCall( node, wanted, draft );
			draft.Say( "InChain" );
			SayArguments( draft );
		}
		draft.Say( " )" );
	}

	private static ExpressionSyntax? FindPlace( ExpressionStatementSyntax node, Draft draft )
	{
		ExpressionSyntax call = node.Expression is AwaitExpressionSyntax one ? one.Expression : node.Expression;

		return call is InvocationExpressionSyntax { Expression: MemberAccessExpressionSyntax { Expression: var place } }
			&& IsPlace( place, draft ) && IsGiving( place, draft ) ? place : null;
	}

	public static void OpenLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( FindPlace( node, draft ) is ExpressionSyntax place )
		{
			draft.SayAt( node.SpanStart, "{ " + Hits.Probe + "Give" );
			SayArguments( draft );
			draft.Say( ", typeof( " );
			TypeNames.Say( GetType( place, draft )!, draft );
			draft.Say( " ) ); " );
		}
	}

	public static void CloseLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( FindPlace( node, draft ) is not null )
		{
			draft.SayAt( node.Span.End, " }" );
		}
	}

	private static void OpenGiving( ExpressionSyntax node, Draft draft )
	{
		if ( !IsPlace( node, draft ) )
		{
			SayHead( node, "Give", draft );
		}
		else if ( node.FirstAncestorOrSelf<ExpressionStatementSyntax>() is not ExpressionStatementSyntax line
			|| FindPlace( line, draft ) != node )
		{
			draft.CopyTo( node.SpanStart );
			draft.Refuse( "copy the call of '{name}' on a structure is no line of its own", "Dispose" );
		}
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		if ( IsGiving( node, draft ) )
		{
			OpenGiving( node, draft );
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
			SayEnd( node, "Take", draft );
		}
		if ( IsGiving( node, draft ) && !IsPlace( node, draft ) )
		{
			SayEnd( node, "Give", draft );
		}
	}

	private static bool IsReceiver( ExpressionSyntax node, Draft draft )
	{
		return node.Parent is MemberAccessExpressionSyntax { Parent: InvocationExpressionSyntax } one
			&& one.Expression == node && IsDispose( one.Name, draft )
			&& node is not (BaseExpressionSyntax or ThisExpressionSyntax);
	}

	private static bool IsGiven( ExpressionSyntax node, Draft draft )
	{
		return IsReceiver( node, draft ) || node.Parent switch
		{
			ConditionalAccessExpressionSyntax { WhenNotNull: InvocationExpressionSyntax call } one
				=> one.Expression == node && call.Expression is MemberBindingExpressionSyntax inner
				&& IsDispose( inner.Name, draft ),
			UsingStatementSyntax one => one.Expression == node,
			EqualsValueClauseSyntax { Parent.Parent.Parent: UsingStatementSyntax } => true,
			EqualsValueClauseSyntax { Parent.Parent.Parent: LocalDeclarationStatementSyntax one }
				=> one.UsingKeyword.IsKind( SyntaxKind.UsingKeyword ),
			_ => false,
		};
	}

	public static bool IsDispose( SimpleNameSyntax name, Draft draft )
	{
		return name.Identifier.Text is "Dispose" or "DisposeAsync"
			|| (name.Identifier.Text == "Close" && IsClose( draft.Model.GetSymbolInfo( name ).Symbol, draft ));
	}

	private static bool IsClose( ISymbol? call, Draft draft )
	{
		while ( call is IMethodSymbol { OverriddenMethod: IMethodSymbol first } )
		{
			call = first;
		}
		return call is not null && !Places.IsOurs( call ) && !Outside.Has( call, draft.Request );
	}
}
