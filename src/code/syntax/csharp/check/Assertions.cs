// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Assertions checks D18: a long function checks what it gets.

	Assertions      It takes memory, 1 time.
	Changing        The first words of a function that changes its object.
	IsChangingCall  An argument with `ref` or `out` changes too.

===============================================================================
*/

using System;
using System.Collections.Frozen;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Assertions
{
	private static readonly FrozenSet<string> Changing = FrozenSet.Create( "Add", "Append", "Clear", "Dequeue",
		"Enqueue", "Insert", "Move", "Pop", "Push", "Remove", "Replace", "Reset", "Set", "Sort", "Write" );

	public static void Read( SyntaxNode function, SyntaxNode body, Report report )
	{
		Walk parts = report.Job.Parts;
		int statements = 0;
		int assertions = 0;

		parts.Start( body );
		while ( parts.TryNext( out SyntaxNode? one ) )
		{
			statements += one is StatementSyntax and not BlockSyntax ? 1 : 0;
			assertions += IsAssertion( one ) ? 1 : 0;
			if ( (Changes.IsChange( one ) || IsChangingCall( one, report )) && IsAsserted( one, body ) )
			{
				report.Add( "D18 an assertion that changes a value", one );
			}
		}
		Debug.Assert( statements >= 0 && assertions >= 0, "the counts only grow" );
		if ( statements > report.Request.Limits["asserted"] && assertions == 0 )
		{
			report.Add( "D18 a function of {count} statements with no assertion", function, statements );
		}
	}

	private static bool IsAssertion( SyntaxNode node )
	{
		return node is InvocationExpressionSyntax call
			&& (Calls.GetName( call ).StartsWith( "Assert", StringComparison.Ordinal )
				|| (call.Expression is MemberAccessExpressionSyntax one
					&& Calls.GetName( one.Expression ) == "Assert"));
	}

	private static bool IsChangingCall( SyntaxNode node, Report report )
	{
		if ( node is ArgumentSyntax { RefKindKeyword.RawKind: not 0 } given )
		{
			return !given.RefKindKeyword.IsKind( SyntaxKind.InKeyword )
				&& given.Expression is not DeclarationExpressionSyntax
				&& given.Expression is not IdentifierNameSyntax { Identifier.Text: "_" };
		}
		return node is InvocationExpressionSyntax call
			&& Changing.GetAlternateLookup<ReadOnlySpan<char>>().Contains( GetVerb( Calls.GetName( call ) ) )
			&& report.Model.GetSymbolInfo( call ).Symbol is IMethodSymbol { IsStatic: false } one
			&& Changes.CanClear( one.ContainingType );
	}

	private static ReadOnlySpan<char> GetVerb( string name )
	{
		int start = name.StartsWith( "Try", StringComparison.Ordinal ) ? "Try".Length : 0;
		int end = start + 1;

		while ( end < name.Length && char.IsLower( name[end] ) )
		{
			end++;
		}
		return name.Length > start ? name.AsSpan( start, end - start ) : [];
	}

	private static bool IsAsserted( SyntaxNode node, SyntaxNode body )
	{
		for ( SyntaxNode? one = node; one is not null && one != body; one = one.Parent )
		{
			if ( one is ArgumentListSyntax { Parent: SyntaxNode call } && IsAssertion( call ) )
			{
				return true;
			}
		}
		return false;
	}
}
