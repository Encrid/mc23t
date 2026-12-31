// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Owners follows an object into the constructor of an object of .NET. The outer
	one can free it, and then the code must not.

	The copy keeps the inner object in a variable, and gives it back after the
	constructor ended. So a constructor that throws hides no leak.

	IsListed  A type of another namespace can have the same name.
	Find      Who frees the object: Freeing. If nobody can know it, the report
	          names the place if the object stays.
	SayFreed  If the call leaves the word out, the value that the constructor
	          states for it counts.
	SayLent   The class around a call of `base` has no object yet. Makers gives
	          the inner one back later.

===============================================================================
*/

using System;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;
using Microsoft.CodeAnalysis.Text;

namespace Syntax;

public static class Owners
{
	private const string Held = "c23_held_";
	private const string Kept = Hits.Probe + "Turn( " + Hits.Probe + "Turn";

	private static SeparatedSyntaxList<ArgumentSyntax> GetArguments( SyntaxNode call )
	{
		return call switch
		{
			BaseObjectCreationExpressionSyntax { ArgumentList: ArgumentListSyntax one } => one.Arguments,
			ConstructorInitializerSyntax one => one.ArgumentList.Arguments,
			PrimaryConstructorBaseTypeSyntax one => one.ArgumentList.Arguments,
			_ => default,
		};
	}

	private static IMethodSymbol? FindMaker( SyntaxNode? call, Draft draft )
	{
		bool isMaking = draft.Request.Kinds.Count > 0 && (call is ConstructorInitializerSyntax
			or PrimaryConstructorBaseTypeSyntax
			|| (call is BaseObjectCreationExpressionSyntax one && Resources.IsTaking( one, draft )));

		return isMaking && draft.Model.GetSymbolInfo( call! ).Symbol is IMethodSymbol made && !Places.IsOurs( made )
			? made : null;
	}

	private static IParameterSymbol? FindParameter( ArgumentSyntax given, SyntaxNode call, IMethodSymbol made )
	{
		int at = GetArguments( call ).IndexOf( given );

		foreach ( IParameterSymbol one in made.Parameters )
		{
			if ( given.NameColon is null ? one.Ordinal == at : one.Name == given.NameColon.Name.Identifier.Text )
			{
				return one;
			}
		}
		return null;
	}

	private static bool IsFirst( IParameterSymbol? parameter, IMethodSymbol made )
	{
		return parameter is not null && SymbolEqualityComparer.Default.Equals(
			Resources.FindLent( made ), parameter );
	}

	private static IParameterSymbol? FindWord( IMethodSymbol made )
	{
		foreach ( IParameterSymbol one in made.Parameters )
		{
			if ( Freeing.GetWord( one.Name ) != Owner.None )
			{
				return one;
			}
		}
		return null;
	}

	private static string FindOther( INamedTypeSymbol type )
	{
		foreach ( IMethodSymbol one in type.InstanceConstructors )
		{
			if ( FindWord( one ) is IParameterSymbol word )
			{
				return word.Name;
			}
		}
		return "";
	}

	private static bool IsListed( INamedTypeSymbol type )
	{
		ReadOnlySpan<char> name = Freeing.GetSpace( type.Name );
		INamespaceSymbol? space = name.IsEmpty ? null : type.ContainingNamespace;

		while ( space is { IsGlobalNamespace: false } && name.EndsWith( space.Name, StringComparison.Ordinal ) )
		{
			name = name[..^space.Name.Length].TrimEnd( '.' );
			space = space.ContainingNamespace;
		}
		return space is { IsGlobalNamespace: true } && name.IsEmpty;
	}

	private static Owner Find( IMethodSymbol made )
	{
		INamedTypeSymbol type = made.ContainingType;

		return Freeing.Find( FindWord( made )?.Name ?? "", FindOther( type ), IsListed( type ) );
	}

	private static bool IsLent( ArgumentSyntax given, Draft draft )
	{
		TypeInfo type = draft.Model.GetTypeInfo( given.Expression );

		return given.RefKindKeyword.IsKind( SyntaxKind.None )
			&& (type.Type ?? type.ConvertedType) is { IsReferenceType: true } one && Resources.IsDisposable( one );
	}

	private static ArgumentSyntax? FindFreed( SyntaxNode? call, Draft draft )
	{
		if ( FindMaker( call, draft ) is not IMethodSymbol made || Outside.Has( made, draft.Request )
			|| Find( made ) != Owner.Outer || Trees.Has( call!, draft.Model ) )
		{
			return null;
		}
		foreach ( ArgumentSyntax one in GetArguments( call! ) )
		{
			if ( IsLent( one, draft ) && IsFirst( FindParameter( one, call!, made ), made ) )
			{
				return one;
			}
		}
		return null;
	}

	private static ArgumentSyntax? FindAnswer( SyntaxNode call, Draft draft )
	{
		IMethodSymbol made = FindMaker( call, draft )!;

		foreach ( ArgumentSyntax one in GetArguments( call ) )
		{
			if ( FindParameter( one, call, made ) is IParameterSymbol word
				&& Freeing.GetWord( word.Name ) != Owner.None )
			{
				return one;
			}
		}
		return null;
	}

	private static bool IsKept( ArgumentSyntax given, SyntaxNode call, Draft draft )
	{
		return FindFreed( call, draft ) is ArgumentSyntax freed
			&& (freed == given || FindAnswer( call, draft ) == given);
	}

	private static bool IsUnclear( ArgumentSyntax given, SyntaxNode call, Draft draft )
	{
		return FindMaker( call, draft ) is IMethodSymbol made && IsLent( given, draft )
			&& (Outside.Has( made, draft.Request ) || Find( made ) != Owner.Code
				|| !IsFirst( FindParameter( given, call, made ), made ));
	}

	private static void SayName( ArgumentSyntax given, Draft draft )
	{
		draft.Say( Held );
		draft.Say( given.SpanStart );
	}

	private static void OpenArgument( ArgumentSyntax given, SyntaxNode call, Draft draft )
	{
		bool isKept = IsKept( given, call, draft );

		if ( isKept || IsUnclear( given, call, draft ) )
		{
			draft.SayAt( given.Expression.SpanStart, isKept ? Kept : Hits.Probe + "Doubt" );
			Trees.SayType( given.Expression, draft );
			SayFirst( given.Expression, isKept, draft );
		}
	}

	private static void SayPlace( SyntaxNode node, Draft draft )
	{
		LinePosition at = node.SyntaxTree.GetLineSpan( node.Span ).StartLinePosition;

		Debug.Assert( draft.Path.Length > 0, "each source has a path" );
		draft.Say( "\"" );
		draft.Say( draft.Path );
		draft.Say( ":" );
		draft.Say( at.Line + 1 );
		draft.Say( ":" );
		draft.Say( at.Character + 1 );
		draft.Say( "\", " );
	}

	private static void SayFirst( ExpressionSyntax node, bool isKept, Draft draft )
	{
		draft.Say( "( " );
		if ( isKept )
		{
			draft.Say( "true, " );
			return;
		}
		SayPlace( node, draft );
	}

	private static void CloseArgument( ArgumentSyntax given, SyntaxNode call, Draft draft )
	{
		bool isKept = IsKept( given, call, draft );

		Debug.Assert( draft.IsBefore( given.Span.End ), "the walk goes forward" );
		if ( isKept )
		{
			draft.SayAt( given.Expression.Span.End, " ) is var " );
			SayName( given, draft );
			SayLent( given, call, draft );
			draft.Say( ", " );
			SayName( given, draft );
		}
		if ( isKept || IsUnclear( given, call, draft ) )
		{
			draft.SayAt( given.Expression.Span.End, " )" );
		}
	}

	private static void SayLent( ArgumentSyntax given, SyntaxNode call, Draft draft )
	{
		ArgumentSyntax freed = FindFreed( call, draft )!;
		ArgumentSyntax last = FindAnswer( call, draft ) ?? freed;

		if ( call is not BaseObjectCreationExpressionSyntax
			&& given == (last.SpanStart > freed.SpanStart ? last : freed) )
		{
			draft.Say( " & " );
			Makers.SayLent( call, draft );
			SayPlace( freed.Expression, draft );
			SayFreed( freed, call, draft );
		}
	}

	private static void SayFreed( ArgumentSyntax freed, SyntaxNode call, Draft draft )
	{
		IParameterSymbol? word = FindWord( FindMaker( call, draft )! );

		Debug.Assert( freed.Parent is ArgumentListSyntax, "a constructor got the object" );
		if ( FindAnswer( call, draft ) is ArgumentSyntax answer )
		{
			draft.Say( Freeing.IsOwned( word!.Name, true ) ? "" : "!" );
			SayName( answer, draft );
		}
		else
		{
			bool isSet = word is { HasExplicitDefaultValue: true, ExplicitDefaultValue: true };

			draft.Say( Freeing.IsOwned( word?.Name ?? "", isSet ) ? "true" : "false" );
		}
		draft.Say( " ? " );
		SayName( freed, draft );
		draft.Say( " : null )" );
	}

	public static void Open( ExpressionSyntax node, Draft draft )
	{
		if ( node.Parent is ArgumentSyntax { Parent.Parent: SyntaxNode call } given )
		{
			OpenArgument( given, call, draft );
		}
		if ( FindFreed( node, draft ) is not null )
		{
			draft.SayAt( node.SpanStart, Hits.Probe + "Own( " );
		}
	}

	public static void Close( ExpressionSyntax node, Draft draft )
	{
		if ( FindFreed( node, draft ) is ArgumentSyntax freed )
		{
			draft.SayAt( node.Span.End, ", " );
			SayFreed( freed, node, draft );
		}
		if ( node.Parent is ArgumentSyntax { Parent.Parent: SyntaxNode call } given )
		{
			CloseArgument( given, call, draft );
		}
	}
}
