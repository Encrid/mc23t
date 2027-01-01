// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Layouts gives the size of each row. It makes the library of the code in
	memory, and .NET tells the size that a structure has there. No function of the
	code runs for it.

	Layouts   The library and its types stay as long as the object. It takes
	          memory.
	Read      A structure is a row if it stands in a collection of a field, or
	          if it has the form of a row. It takes memory.
	AddField  A collection has a function GetEnumerator, and its Current is 1
	          item.
	Add       The size of a structure can depend on a type that the user of a
	          table gives. No number exists for it here.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Reflection;
using System.Reflection.Metadata;
using System.Reflection.PortableExecutable;
using System.Runtime.CompilerServices;
using System.Runtime.Loader;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Emit;

namespace Syntax;

public readonly record struct RowSize( INamedTypeSymbol Type, int Size );

public sealed class Layouts : IDisposable
{
	private const int FirstField = 0x04000001;

	private readonly CSharpCompilation _whole;
	private readonly Request _request;
	private readonly AssemblyLoadContext _place = new( "code" );
	private readonly MemoryStream _made = new();
	private readonly Assembly _code;
	private readonly Type[] _types;
	private readonly HashSet<Type> _known = [];

	public Layouts( CSharpCompilation whole, Request request )
	{
		EmitResult result = whole.Emit( _made );

		Debug.Assert( _made.Length > 0 || !result.Success, "the library is there" );
		if ( !result.Success )
		{
			throw new InvalidDataException( string.Join( '\n', result.Diagnostics
				.Where( static one => one.Severity == DiagnosticSeverity.Error ) ) );
		}
		_whole = whole;
		_request = request;
		_made.Position = 0;
		_place.Resolving += Load;
		_code = _place.LoadFromStream( _made );
		_types = _code.GetTypes();
		_made.Position = 0;
	}

	public List<RowSize> Rows { get; } = [];

	public void Dispose()
	{
		_made.Dispose();
	}

	private Assembly? Load( AssemblyLoadContext place, AssemblyName name )
	{
		foreach ( string path in _request.References )
		{
			if ( Path.GetFileNameWithoutExtension( path.AsSpan() ).SequenceEqual( name.Name ) )
			{
				return place.LoadFromAssemblyPath( path );
			}
		}
		return null;
	}

	public void Read()
	{
		using PEReader file = new( _made );
		int count = file.GetMetadataReader().FieldDefinitions.Count;

		foreach ( Type one in _types )
		{
			Add( one );
		}
		for ( int at = 0; at < count; at++ )
		{
			AddField( _code.ManifestModule.ResolveField( FirstField + at )!.FieldType );
		}
		Debug.Assert( _known.Count >= Rows.Count, "each row is there 1 time" );
	}

	private void AddField( Type type )
	{
		Type? item = type.IsArray ? type.GetElementType()
			: type.GetMethod( "GetEnumerator" )?.ReturnType.GetProperty( "Current" )?.PropertyType;

		Add( item );
		Add( item?.GetProperty( "Key" )?.PropertyType );
		Add( item?.GetProperty( "Value" )?.PropertyType );
	}

	private void Add( Type? type )
	{
		if ( type is not { IsValueType: true, ContainsGenericParameters: false } || type.Assembly != _code
			|| !_known.Add( type ) )
		{
			return;
		}
		if ( _whole.GetTypeByMetadataName( (type.IsGenericType ? type.GetGenericTypeDefinition() : type).FullName! )
			is INamedTypeSymbol found )
		{
			Rows.Add( new RowSize( found, RuntimeHelpers.SizeOf( type.TypeHandle ) ) );
		}
	}
}
