// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Makers follows an object into a class of the project that has a class of .NET
	below it. The call of `base` gives the object away, and the class owns it when
	the whole constructor ended.

	So the copy says when `new` begins and when it ended, and what went into
	`base` between them. A constructor that throws never ends, and its object
	stays. The same is true if .NET makes the object and no `new` stands there.

	IsMaking   A type parameter can stand for such a class.
	CanOwn     The first class below ours that is not ours, and what it takes.
	FindSelf   A constructor that fails can dispose its own object, and that frees
	           the inner one. The class of that constructor. A lambda in it can
	           run later, so it counts nothing.
	SayLent    Stands in the last argument that decides who owns the object.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Makers
{
	private static bool CanOwn( ITypeSymbol type, Draft draft )
	{
		INamedTypeSymbol? one = type as INamedTypeSymbol;

		while ( Places.IsOurs( one ) )
		{
			one = one!.BaseType;
		}
		foreach ( IMethodSymbol made in one?.InstanceConstructors ?? [] )
		{
			if ( Resources.FindLent( made ) is not null )
			{
				return Places.IsOurs( type ) && !Outside.Has( one, draft.Request );
			}
		}
		return false;
	}

	private static bool IsMaking( ExpressionSyntax node, Draft draft )
	{
		return node is BaseObjectCreationExpressionSyntax && Resources.IsTaking( node, draft )
			&& draft.Model.GetTypeInfo( node ).Type is ITypeSymbol type
			&& (type is ITypeParameterSymbol || CanOwn( type, draft ));
	}

	private static void SayType( ITypeSymbol type, Draft draft )
	{
		draft.Say( "typeof( " );
		TypeNames.Say( type, draft );
		draft.Say( " )" );
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		if ( IsMaking( node, draft ) )
		{
			draft.SayAt( node.SpanStart, Hits.Probe + "Finish( " + Hits.Probe + "Begin( " );
			SayType( draft.Model.GetTypeInfo( node ).Type!, draft );
			draft.Say( " ), " );
		}
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		if ( IsMaking( node, draft ) )
		{
			draft.SayAt( node.Span.End, " )" );
		}
	}

	private static INamedTypeSymbol FindClass( SyntaxNode node, Draft draft )
	{
		return (INamedTypeSymbol)draft.Model.GetDeclaredSymbol( node.FirstAncestorOrSelf<TypeDeclarationSyntax>()! )!;
	}

	public static void SayLent( SyntaxNode call, Draft draft )
	{
		Debug.Assert( call is ConstructorInitializerSyntax or PrimaryConstructorBaseTypeSyntax, "a call of base" );
		draft.Say( Hits.Probe + "Lend( " );
		SayType( FindClass( call, draft ), draft );
		draft.Say( ", " );
	}

	private static INamedTypeSymbol? FindSelf( ExpressionStatementSyntax node, Draft draft )
	{
		ExpressionSyntax? name = (node.Expression as InvocationExpressionSyntax)?.Expression;

		if ( name is MemberAccessExpressionSyntax { Expression: ThisExpressionSyntax or BaseExpressionSyntax } one )
		{
			name = one.Name;
		}
		return draft.Request.Kinds.Count > 0 && name is IdentifierNameSyntax word && Resources.IsDispose( word, draft )
			&& Places.FindFunction( node ) is ConstructorDeclarationSyntax
			&& node.FirstAncestorOrSelf<AnonymousFunctionExpressionSyntax>() is null
			&& FindClass( node, draft ) is INamedTypeSymbol type && CanOwn( type, draft ) ? type : null;
	}

	public static void OpenLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( FindSelf( node, draft ) is INamedTypeSymbol type )
		{
			draft.SayAt( node.SpanStart, "{ " + Hits.Probe + "Drop( " );
			SayType( type, draft );
			draft.Say( " ); " );
		}
	}

	public static void CloseLine( ExpressionStatementSyntax node, Draft draft )
	{
		if ( FindSelf( node, draft ) is not null )
		{
			draft.SayAt( node.Span.End, " }" );
		}
	}
}
