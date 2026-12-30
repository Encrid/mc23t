// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Rows does for a test program of C# what rows.h does for one of C. The input
	and the answers have the same form.

	Run  The function gets the words of a row, and its result is the status.

===============================================================================
*/

using System;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;

namespace Toolchain;

public static class Rows
{
	public static int Run( Func<string[], int> answer )
	{
		TextWriter before = Console.Out;
		using StreamWriter written = new( Console.OpenStandardOutput(), new UTF8Encoding( false ) )
		{
			NewLine = "\n",
		};

		Console.SetOut( written );
		Answer( answer );
		Console.SetOut( before );
		return 0;
	}

	private static void Answer( Func<string[], int> answer )
	{
		int row = 0;
		string? line;

		while ( (line = Console.In.ReadLine()) is not null )
		{
			string[] words = line.Split( [' ', '\t'], StringSplitOptions.RemoveEmptyEntries );
			int first = Mark( words );
			string[] rest = [.. words[first..].Select( word => word == "\"\"" ? "" : word )];

			Debug.Assert( first <= words.Length, line );
			row++;
			Console.WriteLine( $"row {row}:" );
			Console.Out.Flush();
			Console.WriteLine( $"status {answer( rest )}\nrow {row} done" );
			Console.Out.Flush();
			Host.Plan.Set( "" );
		}
	}

	private static int Mark( string[] words )
	{
		int at = 0;

		while ( at + 1 < words.Length && words[at] == "+refuse" )
		{
			Host.Plan.Set( words[at + 1] );
			at += 2;
		}
		return at;
	}
}
