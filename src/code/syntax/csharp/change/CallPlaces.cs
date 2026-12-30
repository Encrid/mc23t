// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	CallPlaces writes the place of a call: the file, the member that makes the
	call, and the call. The member has its types before it: `Pool.Take`.

	GetName  A lambda and a local function belong to their member. A constructor
	         has the name of its type, and each operator is `operator`. The lines
	         of a program with no type belong to `Main`.
	Say      The names of the types come from the inside to the outside, so
	         Names of the draft turns them around.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class CallPlaces
{
	private static string GetName( SyntaxNode node, SyntaxNode call )
	{
		return node switch
		{
			BaseTypeDeclarationSyntax one => one.Identifier.Text,
			MethodDeclarationSyntax one => one.Identifier.Text,
			ConstructorDeclarationSyntax one => one.Identifier.Text,
			DestructorDeclarationSyntax one => one.Identifier.Text,
			OperatorDeclarationSyntax or ConversionOperatorDeclarationSyntax => "operator",
			PropertyDeclarationSyntax one => one.Identifier.Text,
			IndexerDeclarationSyntax => "this",
			EventDeclarationSyntax one => one.Identifier.Text,
			BaseFieldDeclarationSyntax one => GetField( one, call ),
			GlobalStatementSyntax => "Main",
			_ => "",
		};
	}

	private static string GetField( BaseFieldDeclarationSyntax node, SyntaxNode call )
	{
		foreach ( VariableDeclaratorSyntax one in node.Declaration.Variables )
		{
			if ( one.Span.Contains( call.Span ) )
			{
				return one.Identifier.Text;
			}
		}
		return "";
	}

	public static void Say( ExpressionSyntax call, Draft draft )
	{
		string divider = ":";

		for ( SyntaxNode? one = call; one is not null; one = one.Parent )
		{
			string name = GetName( one, call );

			if ( name.Length > 0 )
			{
				draft.Names.Push( name );
			}
		}
		Debug.Assert( draft.Names.Count > 0, "each call is in a type or in the lines of a program" );
		draft.Say( draft.Path );
		while ( draft.Names.TryPop( out string? name ) )
		{
			draft.Say( divider );
			draft.Say( name );
			divider = ".";
		}
		draft.Say( ":" );
		draft.Say( Calls.GetName( call ) );
	}
}
