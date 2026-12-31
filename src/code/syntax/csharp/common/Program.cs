// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Program reads C# with the compiler of others. A tool gives the request at
	its input, and gets the answer at its output.

	Main    A check reads all files together too, after each one by itself.
	Follow  It takes memory.

===============================================================================
*/

using System;
using System.Diagnostics;
using System.IO;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public static class Program
{
	private const int Shown = 5;

	public static int Main()
	{
		JsonSerializerOptions form = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
		using Stream input = Console.OpenStandardInput();
		using Stream output = Console.OpenStandardOutput();
		Request request = JsonSerializer.Deserialize<Request>( input, form )!;
		CSharpCompilation whole = new Sources( request ).Compile();
		Readers readers = new( whole, request );

		Debug.Assert( request.Written.IsSubsetOf( request.Files ), "a file that is not compiled is not read" );
		if ( request.Mode != "comments" && HasErrors( whole ) )
		{
			return 1;
		}
		readers.ReadAll();
		if ( request.Mode == "check" )
		{
			Follow( whole, request, readers.Answer );
		}
		JsonSerializer.Serialize( output, readers.Answer, form );
		return 0;
	}

	private static void Follow( CSharpCompilation whole, Request request, Answer answer )
	{
		using Layouts layouts = new( whole, request );
		Code code = new( whole, request );

		new DataReader( code, layouts ).Read();
		answer.Join( code.Answer );
	}

	private static bool HasErrors( CSharpCompilation whole )
	{
		int count = 0;

		foreach ( Diagnostic one in whole.GetDeclarationDiagnostics() )
		{
			if ( one.Severity == DiagnosticSeverity.Error && count < Shown )
			{
				count++;
				Console.Error.WriteLine( one );
			}
		}
		return count > 0;
	}
}
