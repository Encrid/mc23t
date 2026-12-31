// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Rows does for a test program of C# what rows.h does for one of C. The input
	and the answers have the same form.

	Rows      It takes memory.
	AddSign   It takes memory.
	Read      Ends the row before, and is false after the last row. The program
	          answers with the words of the row and gives its Status. What it
	          writes after the last row goes out at once.
	FindPlan  Host has linked the plan of the run to the probe of this program,
	          so the plan stands behind the first function there. A run that
	          refuses calls builds each program and each library of the project
	          from a changed copy, and each of them has a probe. So a library
	          that comes later has the same plan. A program with no probe has
	          no plan, and `+refuse` stops it.
	Mark      `+refuse` and a plan before the words of a row are no words.
	ReadLine  1 buffer holds the row. A longer row makes the buffer larger.
	AddWord   The word `""` is a word with no letter.
	_written  The answers have the same bytes on each system.

===============================================================================
*/

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;

namespace Toolchain;

public sealed class Rows : IDisposable
{
	private readonly StreamWriter _written = new( Console.OpenStandardOutput(), new UTF8Encoding( false ) )
	{
		NewLine = "\n",
	};
	private readonly Plan? _plan = FindPlan();
	private readonly List<(int Start, int End)> _words = [];
	private char[] _text = new char[1 << 10];
	private int _first;
	private int _row;

	public Rows()
	{
		Console.SetOut( _written );
	}

	public int Status { get; set; }

	public int Count => _words.Count - _first;

	public ReadOnlySpan<char> this[int at] => GetWord( at + _first );

	public bool Read()
	{
		End();
		if ( !ReadLine() )
		{
			_written.AutoFlush = true;
			return false;
		}
		Mark();
		Debug.Assert( Count >= 0, "a plan is 2 words" );
		_row++;
		WriteRow( ":" );
		return true;
	}

	public void Dispose()
	{
		_written.Dispose();
	}

	private static Plan? FindPlan()
	{
		object? asked = typeof( Rows ).Assembly.GetType( "Toolchain.Probe" )?.GetField( "Asked" )?.GetValue( null );

		Debug.Assert( asked is null or IList { Count: 1 }, "Host starts before each other line of the program" );
		return asked is IList functions ? (functions[0] as Delegate)?.Target as Plan : null;
	}

	private void End()
	{
		if ( _row > 0 )
		{
			Console.Write( "status " );
			Console.WriteLine( Status );
			WriteRow( " done" );
			_plan?.Set( "" );
			Status = 0;
		}
	}

	private void WriteRow( string end )
	{
		Console.Write( "row " );
		Console.Write( _row );
		Console.WriteLine( end );
		Console.Out.Flush();
	}

	private void Mark()
	{
		_first = 0;
		while ( Count > 1 && this[0] is "+refuse" )
		{
			if ( _plan is null )
			{
				Environment.FailFast( "a row has +refuse, and its case has no sweep, so no call can fail" );
			}
			_plan.Set( this[1] );
			_first += 2;
		}
	}

	private ReadOnlySpan<char> GetWord( int at )
	{
		return _text.AsSpan( _words[at].Start, _words[at].End - _words[at].Start );
	}

	private bool ReadLine()
	{
		int start = 0;
		int count = 0;
		int sign = Console.In.Read();
		bool isFound = sign >= 0;

		_words.Clear();
		while ( sign is >= 0 and not '\n' )
		{
			if ( sign is ' ' or '\t' or '\r' )
			{
				AddWord( start, count );
				start = count;
			}
			else
			{
				count = AddSign( (char)sign, count );
			}
			sign = Console.In.Read();
		}
		AddWord( start, count );
		Debug.Assert( isFound || count == 0, "the input has an end" );
		return isFound;
	}

	private int AddSign( char sign, int count )
	{
		if ( count == _text.Length )
		{
			Array.Resize( ref _text, count * 2 );
		}
		_text[count] = sign;
		return count + 1;
	}

	private void AddWord( int start, int end )
	{
		Debug.Assert( start <= end, "a word goes forward" );
		if ( end > start )
		{
			_words.Add( (start, _text.AsSpan( start, end - start ) is "\"\"" ? start : end) );
		}
	}
}
