// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	FileReader does with 1 file what the request asks for.

	Read  check: the rules, and which file uses which. comments: only the comments.
	      copy: the changed copy of the file.

===============================================================================
*/

namespace Syntax;

public static class FileReader
{
	public static void Read( Report report )
	{
		if ( report.Request.Mode == "comments" )
		{
			Comments.Read( report );
		}
		else if ( report.Request.Mode == "copy" )
		{
			Copy.Write( report );
		}
		else
		{
			Check.Read( report );
		}
	}
}
