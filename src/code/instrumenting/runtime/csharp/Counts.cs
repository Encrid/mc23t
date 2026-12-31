// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Counts keeps what the code takes until it gives it back.

	Keep    It takes memory.
	Counts  It takes memory.
	Open    The program tells that it began, and Keep tells that it ended. If a
	        signal ends it, the run knows of counts that never come.
	Doubt   The object can belong to another one from this place on. If another
	        thread gives it back at the same time, it stays free.
	Lend    The object goes into a class of the project. It belongs to it when the
	        `new` around it ends, and that is Finish.
	Drop    The class disposes itself before that.
	Take    An object counts 1 time, also if 2 calls give it back.
	_types  A structure has no identity, so its type stands for it, with the
	        number of those that live. One that is disposed a second time, or
	        that nobody took, counts nothing.
	_taken  Where each of them was taken. The last one goes first.

===============================================================================
*/

using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;

namespace Toolchain;

public sealed class Counts
{
	private readonly ConcurrentDictionary<(string Path, int Kind), long> _kept = new();
	private readonly ConcurrentDictionary<object, Holder> _held =
		new( ReferenceEqualityComparer.Instance );
	private readonly Makings _makings = new();
	private readonly Lock _lock = new();
	private readonly Dictionary<Type, int> _types = [];
	private readonly Dictionary<(Type Type, int Place), (string Path, int Kind)> _taken = [];
	private readonly string _path = Environment.GetEnvironmentVariable( "C23_LEAKS" ) ?? "";
	private readonly string _name = typeof( Counts ).Assembly.GetName().Name ?? "";
	private int _slots;

	public void Open( int slots )
	{
		if ( _path.Length > 0 && _slots == 0 && slots > 0 )
		{
			CountPage.WriteState( _path, "began ", _name );
		}
		_slots = int.Max( _slots, slots );
	}

	public void Add( string path, int kind, int step )
	{
		long now = _kept.AddOrUpdate( (path, kind), static ( _, one ) => one,
			static ( _, count, one ) => count + one, step );

		Debug.Assert( now is > long.MinValue and < long.MaxValue, "the count has room" );
	}

	public void Take( string path, int kind, object? value )
	{
		if ( value is Type type )
		{
			TakeType( type, path, kind );
			return;
		}
		if ( value is not null )
		{
			Give( value );
			Add( path, kind, _held.TryAdd( value, new Holder( path, kind, "" ) ) ? 1 : 0 );
		}
	}

	public void Give( object? value )
	{
		if ( value is Type type )
		{
			GiveType( type );
			return;
		}
		if ( value is not null && _held.TryRemove( value, out Holder one ) )
		{
			Add( one.Path, one.Kind, -1 );
		}
	}

	public void Doubt( string place, object? value )
	{
		while ( value is not null && _held.TryGetValue( value, out Holder one )
			&& !_held.TryUpdate( value, one with { Place = place }, one ) )
		{
			Thread.SpinWait( 1 );
		}
	}

	public long Begin( Type type )
	{
		return _makings.Begin( type );
	}

	public void Lend( Type maker, string place, object? held )
	{
		Doubt( place, held );
		_makings.Hold( maker, held );
	}

	public void Drop( Type maker )
	{
		Give( _makings.Drop( maker ) );
	}

	public void Finish( long mark )
	{
		Give( _makings.Finish( mark ) );
	}

	private void TakeType( Type type, string path, int kind )
	{
		using Lock.Scope held = _lock.EnterScope();
		int count = _types.GetValueOrDefault( type );

		_taken[(type, count)] = (path, kind);
		_types[type] = count + 1;
		Add( path, kind, 1 );
	}

	private void GiveType( Type type )
	{
		using Lock.Scope held = _lock.EnterScope();
		int count = _types.GetValueOrDefault( type );

		if ( _taken.Remove( (type, count - 1), out (string Path, int Kind) last ) )
		{
			_types[type] = count - 1;
			Add( last.Path, last.Kind, -1 );
		}
	}

	public void Keep()
	{
		if ( _path.Length > 0 && _slots > 0 )
		{
			new CountPage( _kept, _held.Values, _slots ).Write( _path );
			CountPage.WriteState( _path, _name, " ended" );
		}
	}
}
