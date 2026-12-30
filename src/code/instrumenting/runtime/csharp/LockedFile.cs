// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	LockedFile opens a file that several programs write, one after the other.

===============================================================================
*/

using System.IO;
using System.Threading;

namespace Toolchain;

public static class LockedFile
{
	public static FileStream Open( string path )
	{
		FileStream? file = null;

		while ( file is null )
		{
			try
			{
				file = new FileStream( path, FileMode.OpenOrCreate, FileAccess.ReadWrite, FileShare.None );
			}
			catch ( IOException ) when ( File.Exists( path ) )
			{
				Thread.Sleep( 1 );
			}
		}
		return file;
	}
}
