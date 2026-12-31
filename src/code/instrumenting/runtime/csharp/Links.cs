// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Links finds the libraries of [csharp] references, connects the probe of each
	changed copy, and writes what the probes counted when the program ends.

	Links          It takes memory.
	_libraries     The build writes a file with the path of each library.
	Attach         Rows finds the plan in the first function of `Asked`.

===============================================================================
*/

using System;
using System.Collections;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Reflection;
using System.Runtime.Loader;

namespace Toolchain;

public sealed class Links
{
	private readonly Plan _plan = new();
	private readonly Counts _counts = new();
	private readonly Outcomes _outcomes = new();
	private readonly string _list = Environment.GetEnvironmentVariable( "C23_LIBRARIES" ) ?? "";
	private readonly string[] _libraries;

	public Links()
	{
		_libraries = _list.Length == 0 ? [] : File.ReadAllLines( _list );
	}

	public void Keep()
	{
		_outcomes.Keep();
		_counts.Keep();
	}

	public Assembly? FindLibrary( AssemblyLoadContext context, AssemblyName name )
	{
		foreach ( string one in _libraries )
		{
			ReadOnlySpan<char> file = Path.GetFileNameWithoutExtension( one.AsSpan() );

			if ( file.Equals( name.Name, StringComparison.OrdinalIgnoreCase ) )
			{
				return context.LoadFromAssemblyPath( one );
			}
		}
		return null;
	}

	public void Attach( Assembly assembly )
	{
		Type? probe = assembly.IsDynamic ? null : assembly.GetType( "Toolchain.Probe" );

		if ( probe is null )
		{
			return;
		}
		Debug.Assert( probe.GetField( "Hits" ) is not null, "the copy has its own probe" );
		Link( probe, "Asked", _plan.IsRefused );
		Link( probe, "Ended", _plan.End );
		LinkCounts( probe );
		_plan.Open( (string[])probe.GetField( "Keys" )!.GetValue( null )! );
		_outcomes.Watch( (byte[])probe.GetField( "Hits" )!.GetValue( null )! );
	}

	private void LinkCounts( Type probe )
	{
		int slots = (int)probe.GetField( "Slots" )!.GetRawConstantValue()!;

		Debug.Assert( slots >= 0, "each probe says what it counts" );
		Link( probe, "Taken", _counts.Take );
		Link( probe, "Given", _counts.Give );
		Link( probe, "Counted", _counts.Add );
		Link( probe, "Doubted", _counts.Doubt );
		Link( probe, "Begun", _counts.Begin );
		Link( probe, "Lent", _counts.Lend );
		Link( probe, "Dropped", _counts.Drop );
		Link( probe, "Finished", _counts.Finish );
		_counts.Open( slots );
		foreach ( string one in (List<string>)probe.GetField( "Loaded" )!.GetValue( null )! )
		{
			_counts.Add( one, 0, 0 );
		}
	}

	private static void Link( Type probe, string name, Delegate function )
	{
		int place = ((IList)probe.GetField( name )!.GetValue( null )!).Add( function );

		Debug.Assert( place >= 0, "the probe takes each function" );
	}
}
