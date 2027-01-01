// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	PlaceRow is 1 row of the plan of a case: <word>@<place>=<number>. It holds
	places in the text of the plan, and no text.

	Start   Where the word stands. The state follows it, and then the place.
	State   Where the sign of the state stands.
	End     Where the sign `=` stands. A row with no place has it at State.
	Next    Where the next row starts.
	Read    The row that starts at a place of the text.

===============================================================================
*/

using System;
using System.Diagnostics;

namespace Toolchain;

public readonly record struct PlaceRow
{
	public int Start { get; private init; }
	public int State { get; private init; }
	public int End { get; private init; }
	public int Next { get; private init; }

	private const string States = "@+!";

	public static PlaceRow Read( ReadOnlySpan<char> text, int at )
	{
		int start = at;

		while ( start < text.Length && text[start] == ' ' )
		{
			start++;
		}
		ReadOnlySpan<char> row = text[start..];
		int length = row.IndexOf( ' ' );

		row = length < 0 ? row : row[..length];
		int state = row.IndexOfAny( States );
		int end = row.LastIndexOf( '=' );

		Debug.Assert( start + row.Length <= text.Length, "the row is in the text" );
		return state >= 0 && end > state
			? new PlaceRow { Start = start, State = start + state, End = start + end, Next = start + row.Length }
			: new PlaceRow { Start = start, State = start, End = start, Next = start + row.Length };
	}

	public bool Is( ReadOnlySpan<char> text, string word )
	{
		return text[Start..State].SequenceEqual( word );
	}

	public ReadOnlySpan<char> GetPlace( ReadOnlySpan<char> text )
	{
		return State < End ? text[(State + 1)..End] : [];
	}

	public ReadOnlySpan<char> GetNumber( ReadOnlySpan<char> text )
	{
		return State < End ? text[(End + 1)..Next] : [];
	}
}
