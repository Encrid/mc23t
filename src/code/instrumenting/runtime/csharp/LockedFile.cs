// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	LockedFile opens a file that several programs write, one after the other.

	Open  It takes memory.

===============================================================================
*/

using System.IO;
using System.Threading;

namespace Toolchain;

public static class LockedFile
{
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
}
