// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Host prepares a test program before its first line.

	It finds the libraries of [csharp] references, connects the probe of a changed
	copy, and writes what the probe counted when the program ends.

===============================================================================
*/

using System;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;

namespace Toolchain;

public static class Host
{
	[ModuleInitializer]
	public static void Start()
	{
		AssemblyLoadContext.Default.Resolving += FindLibrary;
		AppDomain.CurrentDomain.AssemblyLoad += ( _, loaded ) => Attach( loaded.LoadedAssembly );
		AppDomain.CurrentDomain.ProcessExit += ( _, _ ) => Keep();
		AppDomain.CurrentDomain.UnhandledException += ( _, _ ) => Keep();
		Attach( typeof( Host ).Assembly );
	}

	private static void Keep()
	{
		Outcomes.Keep();
		Counts.Keep();
	}

	private static Assembly? FindLibrary( AssemblyLoadContext context, AssemblyName name )
	{
		string folders = Environment.GetEnvironmentVariable( "C23_LIBRARIES" ) ?? "";
		string? path = folders.Split( Path.PathSeparator, StringSplitOptions.RemoveEmptyEntries )
			.Select( folder => Path.Combine( folder, name.Name + ".dll" ) ).FirstOrDefault( File.Exists );

		return path is null ? null : context.LoadFromAssemblyPath( Path.GetFullPath( path ) );
	}

	private static void Attach( Assembly assembly )
	{
		Type? probe = assembly.IsDynamic ? null : assembly.GetType( "Toolchain.Probe" );

		if ( probe is null )
		{
			return;
		}
		probe.GetField( "Asked" )!.SetValue( null, new Func<string, string, bool, bool>( Plan.IsRefused ) );
		probe.GetField( "Taken" )!.SetValue( null, new Action<string, int, object?>( Counts.Take ) );
		probe.GetField( "Given" )!.SetValue( null, new Action<object?>( Counts.Give ) );
		probe.GetField( "Counted" )!.SetValue( null, new Action<string, int, int>( Counts.Add ) );
		Counts.Open( (int)probe.GetField( "Slots" )!.GetRawConstantValue()! );
		Plan.Open( (string)probe.GetField( "Keys" )!.GetRawConstantValue()! );
		Outcomes.Watch( (byte[])probe.GetField( "Hits" )!.GetValue( null )! );
	}
}
