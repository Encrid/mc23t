// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	CasePlaces follows the places that a case names. The rows of the plan, their
	states and the lines of C23_PLACES are those of runtime/c/places.h.

	CasePlaces  It takes memory.
	Set         A new plan starts with no state. It takes memory.
	Begin       A call comes to its place. The answer is false if the plan asks
	            for a name of a result that the call has not, or gives none.
	IsRefused   The call gives this result now.
	End         The call has ended.
	Wait        A call at a place of `hold` waits here. The lock is free then,
	            since the other thread needs it.
	_ended      How many calls of `until` have ended.
	_lines      What the next Write puts into the file.
	Write       It takes memory.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Threading;

namespace Toolchain;

public sealed class CasePlaces
{
	private readonly Lock _lock = new();
	private readonly string _path = Environment.GetEnvironmentVariable( "C23_PLACES" ) ?? "";
	private readonly List<char> _lines = [];
	private char[] _text = new char[1 << 10];
	private int _length;
	private int _ended;

	private ReadOnlySpan<char> Text => _text.AsSpan( 0, _length );

	public void Set( ReadOnlySpan<char> plan )
	{
		using Lock.Scope held = _lock.EnterScope();

		if ( plan.Length > _text.Length )
		{
			Array.Resize( ref _text, int.Max( plan.Length, _text.Length * 2 ) );
		}
		plan.Replace( _text, ',', ' ' );
		_length = plan.Length;
		_ended = 0;
		Debug.Assert( _length <= _text.Length, "the text has room" );
	}

	private PlaceRow Read( int at )
	{
		return PlaceRow.Read( Text, at );
	}

	private bool IsAt( PlaceRow row, ReadOnlySpan<char> place )
	{
		ReadOnlySpan<char> named = row.GetPlace( Text );

		return named.StartsWith( place ) && (named.Length == place.Length || named[place.Length] == ':');
	}

	public bool Begin( ReadOnlySpan<char> place, bool isNamed )
	{
		using Lock.Scope held = _lock.EnterScope();
		bool isSaid = false;
		bool isRight = true;

		for ( PlaceRow row = Read( 0 ); row.Start < _length; row = Read( row.Next ) )
		{
			if ( IsAt( row, place ) )
			{
				isRight &= !row.Is( Text, "at" ) || isNamed == (row.GetPlace( Text ).Length > place.Length);
				Come( row, isSaid ? [] : place );
				isSaid = true;
			}
		}
		Write();
		Debug.Assert( isSaid || isRight, "a plan that does not name the place asks for nothing" );
		return isRight;
	}

	private void Come( PlaceRow row, ReadOnlySpan<char> said )
	{
		if ( _text[row.State] == '@' )
		{
			_text[row.State] = '+';
			Say( "ran ", said );
		}
		if ( row.Is( Text, "trap" ) && IsStarted( row.GetNumber( Text ) ) )
		{
			Finish( row, "trapped " );
		}
	}

	public bool IsRefused( ReadOnlySpan<char> place, ReadOnlySpan<char> result )
	{
		using Lock.Scope held = _lock.EnterScope();

		for ( PlaceRow row = Read( 0 ); row.Start < _length; row = Read( row.Next ) )
		{
			if ( row.Is( Text, "at" ) && IsAt( row, place )
				&& row.GetPlace( Text )[place.Length..].SequenceEqual( result ) && IsStarted( row.GetNumber( Text ) ) )
			{
				Finish( row, "refused " );
				Write();
				return true;
			}
		}
		return false;
	}

	public void Wait( ReadOnlySpan<char> place )
	{
		int times = GetTimes( place );

		while ( Volatile.Read( ref _ended ) < times )
		{
			Thread.Sleep( 1 );
		}
	}

	private int GetTimes( ReadOnlySpan<char> place )
	{
		using Lock.Scope held = _lock.EnterScope();
		bool isHeld = false;
		int times = 0;

		for ( PlaceRow row = Read( 0 ); row.Start < _length; row = Read( row.Next ) )
		{
			isHeld |= row.Is( Text, "hold" ) && IsAt( row, place );
			if ( row.Is( Text, "" ) && row.GetPlace( Text ) is "times" )
			{
				times = int.Parse( row.GetNumber( Text ), NumberStyles.None, CultureInfo.InvariantCulture );
			}
		}
		Debug.Assert( times >= 0, "a number of calls" );
		return isHeld ? times : 0;
	}

	public void End( ReadOnlySpan<char> place )
	{
		using Lock.Scope held = _lock.EnterScope();
		ReadOnlySpan<char> call = place[(place.LastIndexOf( ':' ) + 1)..];

		for ( PlaceRow row = Read( 0 ); row.Start < _length; row = Read( row.Next ) )
		{
			if ( row.Is( Text, "after" ) && IsAt( row, place ) )
			{
				_text[row.State] = '!';
			}
			_ended += row.Is( Text, "until" ) && row.GetPlace( Text ).SequenceEqual( call ) ? 1 : 0;
		}
	}

	private bool IsStarted( ReadOnlySpan<char> number )
	{
		for ( PlaceRow row = Read( 0 ); row.Start < _length; row = Read( row.Next ) )
		{
			if ( row.Is( Text, "after" ) && row.GetNumber( Text ).SequenceEqual( number ) )
			{
				return _text[row.State] == '!';
			}
		}
		return true;
	}

	private void Finish( PlaceRow row, string word )
	{
		Debug.Assert( row.State < row.End, "a row that ends has a place" );
		if ( _text[row.State] != '!' )
		{
			_text[row.State] = '!';
			Say( word, row.GetNumber( Text ) );
		}
	}

	private void Say( string word, ReadOnlySpan<char> rest )
	{
		if ( !rest.IsEmpty )
		{
			_lines.AddRange( word );
			_lines.AddRange( rest );
			_lines.Add( '\n' );
		}
	}

	private void Write()
	{
		if ( _path.Length > 0 && _lines.Count > 0 )
		{
			using FileStream file = LockedFile.Open( _path );
			using StreamWriter lines = new( file );

			file.Position = file.Length;
			lines.Write( CollectionsMarshal.AsSpan( _lines ) );
		}
		_lines.Clear();
	}
}
