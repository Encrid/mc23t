// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Plan decides which call fails, from the text of the case or of a row.

	Plan      It takes memory.
	Set       Ends the program if no result has that name. Else the case would
	          look as if the call had failed. It takes memory.
	_case     The plan of the whole case. The plan of a row takes its place.
	_text     The plan: the name of each result, `=`, and the number of its
	          call.
	_numbers  The number of the last call of each function in this thread, for
	          RefuseSame.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.Linq;

namespace Toolchain;

public sealed class Plan
{
	private readonly ConcurrentDictionary<string, int> _counted = new();
	private readonly ConcurrentDictionary<(int Thread, string Call), int> _numbers = new();
	private readonly HashSet<string> _known = [];
	private readonly string _case = Environment.GetEnvironmentVariable( "C23_FAIL" ) ?? "";
	private char[] _text = new char[1 << 8];
	private int _length;

	public Plan()
	{
		Set( _case );
	}

	public void Open( string[] keys )
	{
		_known.UnionWith( keys );
		Check();
	}

	public void Set( ReadOnlySpan<char> calls )
	{
		_counted.Clear();
		if ( calls.Length > _text.Length )
		{
			Array.Resize( ref _text, int.Max( calls.Length, _text.Length * 2 ) );
		}
		calls.CopyTo( _text );
		_length = calls.Length;
		Check();
	}

	public bool IsRefused( string call, string key, bool isNew )
	{
		(int, string) mine = (Environment.CurrentManagedThreadId, call);

		if ( isNew )
		{
			_numbers[mine] = _counted.AddOrUpdate( call, 1, static ( _, count ) => count + 1 );
		}
		return GetNumber( key ) is int number && number > 0 && number == _numbers[mine];
	}

	private int GetNumber( ReadOnlySpan<char> key )
	{
		ReadOnlySpan<char> text = _text.AsSpan( 0, _length );

		foreach ( Range one in text.SplitAny( ' ', ',' ) )
		{
			ReadOnlySpan<char> row = text[one];
			int end = GetEnd( row );

			if ( end > 0 && row[..end].SequenceEqual( key ) )
			{
				return int.Parse( row[(end + 1)..], NumberStyles.None, CultureInfo.InvariantCulture );
			}
		}
		return 0;
	}

	private static int GetEnd( ReadOnlySpan<char> row )
	{
		int end = row.IndexOf( '=' );

		Debug.Assert( end > 0 || row.IsEmpty, "a row of the plan has a name and a number" );
		return end;
	}

	private void Check()
	{
		ReadOnlySpan<char> text = _text.AsSpan( 0, _length );

		foreach ( Range one in text.SplitAny( ' ', ',' ) )
		{
			if ( !text[one].IsEmpty && _known.Count > 0 )
			{
				CheckKey( text[one][..GetEnd( text[one] )] );
			}
		}
	}

	private void CheckKey( ReadOnlySpan<char> key )
	{
		if ( !_known.GetAlternateLookup<ReadOnlySpan<char>>().Contains( key ) )
		{
			Environment.FailFast( $"the plan of the refused calls names {key}, and its results are: "
				+ string.Join( ' ', _known.Order( StringComparer.Ordinal ) ) );
		}
	}
}
