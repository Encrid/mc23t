// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Host prepares a test program before its first line.

	Start  The program has no place where it could make this object, since it is
	       the code of others. So .NET calls Start, and the functions that .NET
	       calls later hold the object.

===============================================================================
*/

using System;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;

namespace Toolchain;

public static class Host
{
	[ModuleInitializer]
	public static void Start()
	{
		Links links = new();

		AssemblyLoadContext.Default.Resolving += links.FindLibrary;
		AppDomain.CurrentDomain.AssemblyLoad += ( _, loaded ) => links.Attach( loaded.LoadedAssembly );
		AppDomain.CurrentDomain.ProcessExit += ( _, _ ) => links.Keep();
		AppDomain.CurrentDomain.UnhandledException += ( _, _ ) => links.Keep();
		links.Attach( typeof( Host ).Assembly );
	}
}
