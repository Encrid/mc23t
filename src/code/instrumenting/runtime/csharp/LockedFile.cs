// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	LockedFile opens a file that several programs write.

	Open        They write one after the other. It takes memory.
	OpenShared  They write at the same time, each one its own bytes. A file that
	            another program holds is tried again for 2 seconds. Then it tells
	            the text that system.h tells for C, and the program ends with the
	            error.

===============================================================================
*/

using System;
using System.Diagnostics;
using System.IO;
using System.Threading;

using Microsoft.Win32.SafeHandles;

namespace Toolchain;

public static class LockedFile
{
	private const int Turns = 100;
	private const int Turn = 20;

	public static FileStream Open( string path )
	{
		while ( true )
		{
			try
			{
				return new FileStream( path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None );
			}
			catch ( IOException ) when ( File.Exists( path ) )
			{
				Thread.Sleep( 1 );
			}
		}
	}

	public static SafeFileHandle OpenShared( string path )
	{
		Debug.Assert( path.Length > 0, "the results have a file" );
		for ( int turn = 0; ; turn++ )
		{
			try
			{
				return File.OpenHandle( path, FileMode.Open, FileAccess.Write, FileShare.ReadWrite );
			}
			catch ( IOException ) when ( turn < Turns && File.Exists( path ) )
			{
				Thread.Sleep( Turn );
			}
			catch ( IOException )
			{
				TellStop( path );
				throw;
			}
			catch ( UnauthorizedAccessException )
			{
				TellStop( path );
				throw;
			}
		}
	}

	private static void TellStop( string path )
	{
		Console.Error.Write( "c23 stopped this program, since it cannot open its results: " );
		Console.Error.WriteLine( path );
	}
}
