// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Host prepares a test program before its first line.

	It finds the libraries of [csharp] references, connects the probe of a changed
	copy, and writes what the probe counted when the program ends.

	Host           It takes memory.
	ReadLibraries  The build writes a file with the path of each library. It
	               takes memory.

===============================================================================
*/

using System;
using System.Collections;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;

namespace Toolchain;

public static class Host
{
	public static readonly Plan Plan = new();
	private static readonly Counts Counts = new();
	private static readonly Outcomes Outcomes = new();
	private static readonly string List = Environment.GetEnvironmentVariable( "C23_LIBRARIES" ) ?? "";
	private static readonly string[] Libraries = ReadLibraries();
	private static readonly Func<string, string, bool, bool> Asked = Plan.IsRefused;
	private static readonly Action<string> Ended = Plan.End;
	private static readonly Action<string, int, object?> Taken = Counts.Take;
	private static readonly Action<object?> Given = Counts.Give;
	private static readonly Action<string, int, int> Counted = Counts.Add;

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

	private static string[] ReadLibraries()
	{
		return List.Length == 0 ? [] : File.ReadAllLines( List );
	}

	private static Assembly? FindLibrary( AssemblyLoadContext context, AssemblyName name )
	{
		foreach ( string one in Libraries )
		{
			ReadOnlySpan<char> file = Path.GetFileNameWithoutExtension( one.AsSpan() );

			if ( file.Equals( name.Name, StringComparison.OrdinalIgnoreCase ) )
			{
				return context.LoadFromAssemblyPath( one );
			}
		}
		return null;
	}

	private static void Attach( Assembly assembly )
	{
		Type? probe = assembly.IsDynamic ? null : assembly.GetType( "Toolchain.Probe" );

		if ( probe is null )
		{
			return;
		}
		Debug.Assert( probe.GetField( "Hits" ) is not null, "the copy has its own probe" );
		Link( probe, "Asked", Asked );
		Link( probe, "Ended", Ended );
		Link( probe, "Taken", Taken );
		Link( probe, "Given", Given );
		Link( probe, "Counted", Counted );
		Counts.Open( (int)probe.GetField( "Slots" )!.GetRawConstantValue()! );
		Plan.Open( (string[])probe.GetField( "Keys" )!.GetValue( null )! );
		Outcomes.Watch( (byte[])probe.GetField( "Hits" )!.GetValue( null )! );
	}

	private static void Link( Type probe, string name, Delegate function )
	{
		int place = ((IList)probe.GetField( name )!.GetValue( null )!).Add( function );

		Debug.Assert( place >= 0, "the probe takes each function" );
	}
}
