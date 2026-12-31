// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Sources compiles the files of a request. 1 buffer holds the bytes of the file
	that is read.

	Sources  It takes memory.
	Compile  It takes memory.
	Read     A file with more bytes than the buffer makes it larger. It takes
	         memory.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Text;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.Text;
using Microsoft.Win32.SafeHandles;

namespace Syntax;

public sealed class Sources( Request request )
{
	private readonly CSharpParseOptions _form = new( LanguageVersion.CSharp15, preprocessorSymbols: ["DEBUG"] );
	private readonly List<SyntaxTree> _trees = [];
	private readonly List<MetadataReference> _references = [];
	private byte[] _bytes = new byte[1 << 16];

	public CSharpCompilation Compile()
	{
		OutputKind kind = request.Program ? OutputKind.ConsoleApplication : OutputKind.DynamicallyLinkedLibrary;

		foreach ( string path in request.Files )
		{
			_trees.Add( CSharpSyntaxTree.ParseText( Read( path ), _form, path ) );
		}
		foreach ( string path in request.References )
		{
			_references.Add( MetadataReference.CreateFromFile( path ) );
		}
		return CSharpCompilation.Create( "code", _trees, _references, new CSharpCompilationOptions( kind,
			allowUnsafe: true, metadataImportOptions: MetadataImportOptions.All ) );
	}

	private SourceText Read( string path )
	{
		using SafeFileHandle file = File.OpenHandle( path );
		int size = (int)RandomAccess.GetLength( file );
		int read;

		if ( size > _bytes.Length )
		{
			Array.Resize( ref _bytes, int.Max( size, _bytes.Length * 2 ) );
		}
		read = RandomAccess.Read( file, _bytes.AsSpan( 0, size ), 0 );
		Debug.Assert( read == size, path );
		return SourceText.From( _bytes, read, Encoding.UTF8 );
	}
}
