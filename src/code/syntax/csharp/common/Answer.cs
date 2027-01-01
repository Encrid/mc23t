// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Answer holds what the program found: 1 for each thread, and 1 for all.

	Answer  It takes memory.
	Fault   What is a fixed sentence and starts with the name of the rule. The
	        tool puts Name and Count into it, so no fault makes a text.
	Uses    A file and a different one. Outside has a file and a library, and
	        Takers a file and a function of it that takes memory.
	Asked   A call that a test can refuse. The part of Text from Start to End is
	        its place.
	Add     Each one is there 1 time.
	Text    All changed copies, one after the other. A row of Copies has the
	        end of its copy, and says if the copy counts what it takes. The text
	        is made 1 time, for the output.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using System.Text.Json.Serialization;

namespace Syntax;

public readonly record struct Fault( string Path, string What, int Line )
{
	public string Name { get; init; } = "";
	public int Count { get; init; }
}

public readonly record struct Row( string Path, string Kind, int Line )
{
	public int Col { get; init; }
}

public readonly record struct Use( string Path, string Other );

public readonly record struct Copied( string Path, int End, bool Counts );

public readonly record struct Asked( int Start, int End, string Call );

public sealed class Answer
{
	public List<Fault> Faults { get; } = [];
	public List<Row> Rows { get; } = [];
	public List<Copied> Copies { get; } = [];
	public List<Asked> Asked { get; } = [];
	public HashSet<Use> Takers { get; } = [];
	public HashSet<Use> Uses { get; } = [];
	public HashSet<Use> Outside { get; } = [];
	public string Text => Written.ToString();

	[JsonIgnore]
	public Page Written { get; } = new();

	public static void Add<T>( HashSet<T> known, T one )
	{
		bool isNew = known.Add( one );

		Debug.Assert( isNew || known.Contains( one ), "each one is there" );
	}

	public void Join( Answer other )
	{
		int before = Written.Length;

		Faults.AddRange( other.Faults );
		Rows.AddRange( other.Rows );
		Uses.UnionWith( other.Uses );
		Outside.UnionWith( other.Outside );
		Takers.UnionWith( other.Takers );
		Written.Join( other.Written );
		Debug.Assert( Written.Length >= before, "the text only grows" );
		foreach ( Copied one in other.Copies )
		{
			Copies.Add( one with { End = before + one.End } );
		}
		foreach ( Asked one in other.Asked )
		{
			Asked.Add( one with { Start = before + one.Start, End = before + one.End } );
		}
	}
}
