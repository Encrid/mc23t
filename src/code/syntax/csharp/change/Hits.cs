// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Hits writes the calls that tell the probe of a branch. Each branch has 2
	places. A function and a case use only the second one.

	Name   A variable of the copy for 1 branch. No name of the source starts
	       like it.
	Start  A constant at the end of the copy: changed_copy.py writes it when the
	       places of all files are known.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;

namespace Syntax;

public static class Hits
{
	public const string Probe = "global::Toolchain.Probe.";
	public const string Start = "MtcStart.At + ";
	private const string Name = "mtc_";

	public static bool IsNumbered( SyntaxNode? node, Draft draft )
	{
		return node is not null && draft.Numbers.ContainsKey( node );
	}

	public static void SayCall( SyntaxNode? node, Draft draft )
	{
		draft.Say( Probe + "Hit( " + Start );
		draft.Say( draft.Numbers[node!] + 1 );
		draft.Say( " )" );
	}

	public static void SayLine( SyntaxNode? node, Draft draft )
	{
		draft.Say( " " );
		SayCall( node, draft );
		draft.Say( ";" );
	}

	public static void SayPlace( string call, SyntaxNode node, Draft draft )
	{
		Debug.Assert( draft.Numbers[node] % 2 == 0, "each branch has 2 places" );
		draft.Say( call );
		draft.Say( "( " + Start );
		draft.Say( draft.Numbers[node] );
	}

	public static void SayNumber( SyntaxNode node, int side, Draft draft )
	{
		draft.Say( Start );
		draft.Say( draft.Numbers[node] + side );
	}

	public static void SayName( SyntaxNode node, Draft draft )
	{
		draft.Say( Name );
		draft.Say( draft.Numbers[node] );
	}
}
