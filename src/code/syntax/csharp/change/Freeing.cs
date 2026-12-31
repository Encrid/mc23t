// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Freeing knows what a constructor of .NET does with an object that it gets.
	The rule tests/instrumenting/owned_objects.py tries each public type of .NET,
	so a new .NET that does something else is a fault there.

	GetWord   The parameters of .NET that decide it.
	GetSpace  Such a type frees the object, and .NET does not say it. This is its
	          namespace. Each other type has an empty one.
	Find      The word of the constructor, or the word that another constructor of
	          the type has, or the type alone. An empty word is none.
	IsOwned   What the value of the word says.

===============================================================================
*/

namespace Syntax;

public static class Freeing
{
	public static Owner GetWord( string name )
	{
		return name switch
		{
			"leaveOpen" or "leaveInnerStreamOpen" => Owner.Code,
			"disposeHandler" or "ownsSocket" => Owner.Outer,
			_ => Owner.None,
		};
	}

	public static string GetSpace( string type )
	{
		return type switch
		{
			"BufferedStream" or "FileStream" => "System.IO",
			"AnonymousPipeServerStream" or "AnonymousPipeClientStream" or "NamedPipeServerStream"
				or "NamedPipeClientStream" => "System.IO.Pipes",
			"Socket" => "System.Net.Sockets",
			"StreamContent" or "BrotliCompressedContent" or "GZipCompressedContent" or "ZstandardCompressedContent"
				or "DelegatingHandler" or "MessageProcessingHandler" => "System.Net.Http",
			"AlternateView" or "Attachment" or "AttachmentBase" or "LinkedResource" => "System.Net.Mail",
			"ResourceReader" or "ResourceSet" or "ResourceWriter" => "System.Resources",
			"XmlTextReader" or "XmlTextWriter" or "XmlValidatingReader" => "System.Xml",
			"TextWriterTraceListener" or "DelimitedListTraceListener" or "XmlWriterTraceListener"
				=> "System.Diagnostics",
			"AsyncServiceScope" => "Microsoft.Extensions.DependencyInjection",
			_ => "",
		};
	}

	public static Owner Find( string word, string other, bool isListed )
	{
		if ( word.Length > 0 || other.Length > 0 )
		{
			return word.Length == 0 && other == "ownsSocket" ? Owner.Code : Owner.Outer;
		}
		return isListed ? Owner.Outer : Owner.None;
	}

	public static bool IsOwned( string word, bool value )
	{
		return GetWord( word ) == Owner.Code ? !value : value || word.Length == 0;
	}
}
