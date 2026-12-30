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

public sealed class Plan
{
	private readonly ConcurrentDictionary<string, int> _counted = new();
	private readonly HashSet<string> _known = [];
	private Dictionary<string, int> _asked = Read( Environment.GetEnvironmentVariable( "C23_FAIL" ) ?? "" );

	private readonly ConcurrentDictionary<(int Thread, string Call), int> _numbers = new();

	public void Open( string keys )
	{
		_known.UnionWith( keys.Split( ' ', StringSplitOptions.RemoveEmptyEntries ) );
		Check();
	}

	public void Set( string calls )
	{
		_counted.Clear();
		_asked = Read( calls );
		Check();
	}

	public bool IsRefused( string call, string key, bool isNew )
	{
		(int, string) mine = (Environment.CurrentManagedThreadId, call);

		if ( isNew )
		{
			_numbers[mine] = _counted.AddOrUpdate( call, 1, ( _, count ) => count + 1 );
		}
		return _asked.TryGetValue( key, out int number ) && number == _numbers[mine];
	}

	private void Check()
	{
		string? wrong = _asked.Keys.FirstOrDefault( key => _known.Count > 0 && !_known.Contains( key ) );

		if ( wrong is not null )
		{
			Environment.FailFast( $"the plan of the refused calls names {wrong}, and its results are:"
				+ string.Concat( _known.Order( StringComparer.Ordinal ).Select( key => " " + key ) ) );
		}
	}

	private static Dictionary<string, int> Read( string calls )
	{
		return calls.Split( [' ', ','], StringSplitOptions.RemoveEmptyEntries ).Select( one => one.Split( '=' ) )
			.ToDictionary( pair => pair[0], pair => int.Parse( pair[1], CultureInfo.InvariantCulture ) );
	}
}
