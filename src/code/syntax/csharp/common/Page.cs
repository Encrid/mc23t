// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Page is a text that grows. All parts go into 1 block.

	ToString  It takes memory.
	Take      It takes memory.
	Page      It takes memory.
	Digits    The most signs of a number, with its minus.

===============================================================================
*/

using System;
using System.Diagnostics;
using System.Globalization;
using Microsoft.CodeAnalysis.Text;

namespace Syntax;

public sealed class Page
{
	private const int Digits = 11;

	private char[] _text = new char[1 << 16];

	public int Length { get; private set; }

	public override string ToString()
	{
		return new( _text, 0, Length );
	}

	private Span<char> Take( int count )
	{
		int start = Length;

		if ( start + count > _text.Length )
		{
			Array.Resize( ref _text, int.Max( start + count, _text.Length * 2 ) );
		}
		Length += count;
		return _text.AsSpan( start, count );
	}

	public void Add( string text )
	{
		text.CopyTo( Take( text.Length ) );
	}

	public void AddNumber( int number )
	{
		int start = Length;
		bool isWritten = number.TryFormat( Take( Digits ), out int count, default, CultureInfo.InvariantCulture );

		Debug.Assert( isWritten, "a number has room" );
		Length = start + count;
	}

	public void AddPart( SourceText source, TextSpan part )
	{
		int start = Length;
		Span<char> room = Take( part.Length );

		Debug.Assert( room.Length == part.Length, "the part has room" );
		source.CopyTo( part.Start, _text, start, part.Length );
	}

	public void Join( Page other )
	{
		other._text.AsSpan( 0, other.Length ).CopyTo( Take( other.Length ) );
	}
}
