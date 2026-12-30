// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Program reads the request, compiles the files in memory, and runs what the
	request asks for.

	FindErrors  A name that the compiler does not know has no type. Then no rule
	            can judge it, and the fault passes in silence.
	Read        Each file has an answer of its own, so more files at the same time
	            give the same bytes.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Text;
using System.Text.Json;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public static class Program
{
	public static int Main()
	{
		JsonSerializerOptions form = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
		using Stream input = Console.OpenStandardInput();
		using Stream output = Console.OpenStandardOutput();
		Request request = JsonSerializer.Deserialize<Request>( input, form )!;
		CSharpCompilation whole = Compile( request );
		string errors = request.Mode == "comments" ? "" : FindErrors( whole );

		Debug.Assert( request.Written.TrueForAll( request.Files.Contains ), "a file that is not compiled is not read" );
		if ( errors.Length > 0 )
		{
			Console.Error.WriteLine( errors );
			return 1;
		}
		JsonSerializer.Serialize( output, ReadAll( whole, request ), form );
		return 0;
	}

	private static Answer ReadAll( CSharpCompilation whole, Request request )
	{
		Dictionary<SyntaxTree, SemanticModel> models = whole.SyntaxTrees
			.ToDictionary( tree => tree, tree => whole.GetSemanticModel( tree ) );
		Answer answer = new();

		foreach ( Answer one in whole.SyntaxTrees.Where( tree => request.Written.Contains( tree.FilePath ) )
			.AsParallel().AsOrdered().WithDegreeOfParallelism( request.Jobs )
			.Select( tree => Read( models[tree], request ) ) )
		{
			answer.Join( one );
		}
		if ( request.Mode == "check" )
		{
			Graph.Read( models, request, answer );
		}
		return answer;
	}

	private static Answer Read( SemanticModel model, Request request )
	{
		Answer answer = new();

		if ( request.Mode == "comments" )
		{
			Comments.Read( model.SyntaxTree, answer );
		}
		else if ( request.Mode == "copy" )
		{
			Copy.Write( model, request, answer );
		}
		else
		{
			Check.Read( model, request, answer );
		}
		return answer;
	}

	private static string FindErrors( CSharpCompilation whole )
	{
		return string.Join( '\n', whole.GetDeclarationDiagnostics()
			.Where( one => one.Severity == DiagnosticSeverity.Error ).Take( 5 )
			.Select( one => one.ToString() ) );
	}

	private static CSharpCompilation Compile( Request request )
	{
		CSharpParseOptions form = new( LanguageVersion.CSharp15, preprocessorSymbols: ["DEBUG"] );
		OutputKind kind = request.Program ? OutputKind.ConsoleApplication : OutputKind.DynamicallyLinkedLibrary;

		return CSharpCompilation.Create( "code",
			request.Files.Select( path => CSharpSyntaxTree.ParseText(
				File.ReadAllText( Path.Combine( request.Root, path ) ), form, path, Encoding.UTF8 ) ),
			request.References.Select( path => MetadataReference.CreateFromFile( path ) ),
			new CSharpCompilationOptions( kind, allowUnsafe: true,
				metadataImportOptions: MetadataImportOptions.All ) );
	}
}
