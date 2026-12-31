// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	ChainExtensions gives the probe to a value that follows a `?.`. No call can go
	around such a value, so these stand behind it.

===============================================================================
*/

namespace Toolchain;

internal static class ChainExtensions
{
	public static T SeeInChain<T>( this T value, int at )
	{
		return Probe.See( at, value );
	}

	public static T TakeInChain<T>( this T value, string path, int kind )
	{
		return Probe.Take( path, kind, value );
	}

	public static T GiveInChain<T>( this T value, string path, int kind )
	{
		return Probe.Give( path, kind, value );
	}

	public static T GainInChain<T>( this T value, string path, int kind )
	{
		return Probe.Gain( path, kind, value );
	}

	public static T LoseInChain<T>( this T value, string path, int kind )
	{
		return Probe.Lose( path, kind, value );
	}
}
