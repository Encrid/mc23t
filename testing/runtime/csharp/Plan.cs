// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Plan decides which call fails, from the text of the case or of a row.

	Set       Ends the program if no result has that name. Else the case would
	          look as if the call had failed.
	_numbers  The number of the last call of each function in this thread, for
	          RefuseSame.


===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;

namespace Toolchain;

public static class Plan
{
	private static readonly ConcurrentDictionary<string, int> Counted = new();
	private static readonly HashSet<string> Known = [];
	private static Dictionary<string, int> _asked = Read( Environment.GetEnvironmentVariable( "C23_FAIL" ) ?? "" );

	[ThreadStatic]
	private static Dictionary<string, int>? _numbers;

	public static void Open( string keys )
	{
		Known.UnionWith( keys.Split( ' ', StringSplitOptions.RemoveEmptyEntries ) );
		Check();
	}

	public static void Set( string calls )
	{
		Counted.Clear();
		_asked = Read( calls );
		Check();
	}

	public static bool IsRefused( string call, string key, bool isNew )
	{
		_numbers ??= [];
		if ( isNew )
		{
			_numbers[call] = Counted.AddOrUpdate( call, 1, ( _, count ) => count + 1 );
		}
		return _asked.TryGetValue( key, out int number ) && number == _numbers[call];
	}

	private static void Check()
	{
		string? wrong = _asked.Keys.FirstOrDefault( key => Known.Count > 0 && !Known.Contains( key ) );

		if ( wrong is not null )
		{
			Environment.FailFast( $"the plan of the refused calls names {wrong}, and its results are:"
				+ string.Concat( Known.Order( StringComparer.Ordinal ).Select( key => " " + key ) ) );
		}
	}

	private static Dictionary<string, int> Read( string calls )
	{
		return calls.Split( [' ', ','], StringSplitOptions.RemoveEmptyEntries ).Select( one => one.Split( '=' ) )
			.ToDictionary( pair => pair[0], pair => int.Parse( pair[1], CultureInfo.InvariantCulture ) );
	}
}
