// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Trial makes each public type of .NET that has `Dispose` and takes an object
	with `Dispose`. It then disposes the outer object, and looks at the inner one.

	Each line of the answer has 5 parts with a tab between them: the name of the
	constructor, the parameter with the inner object, the value of the word that
	decides it, what Freeing says, and what .NET did. That is `freed`, `stays`, or
	the error that made the trial impossible.

	s_own     A class for each type that is abstract. It has the same constructors.
	Make      An inner object that shows if it was disposed.
	Pipe      Linux takes a socket for a pipe with a name.
	Fill      A value for each other parameter.
	IsOver    A type with no sign of its end refuses its use then.
	WriteRow  Freeing decides about the first object only. An object that goes in
	          after it has no answer there.

===============================================================================
*/

using System;
using System.Collections;
using System.Collections.Generic;
using System.ComponentModel;
using System.Data;
using System.Data.Common;
using System.Diagnostics.Tracing;
using System.IO;
using System.IO.Compression;
using System.IO.Pipes;
using System.Linq;
using System.Net.Http;
using System.Net.Mail;
using System.Net.Mime;
using System.Net.Security;
using System.Net.Sockets;
using System.Reflection;
using System.Resources;
using System.Runtime.InteropServices;
using System.Security;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Security.Principal;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Transactions;
using System.Xml;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Win32.SafeHandles;
using Syntax;

public interface INoted
{
	bool IsFreed { get; }
}

public sealed class NotedStream( byte[] text ) : MemoryStream( text ), INoted
{
	public bool IsFreed { get; private set; }

	protected override void Dispose( bool disposing )
	{
		IsFreed = true;
		base.Dispose( disposing );
	}
}

public sealed class NotedReader() : StringReader( "<a/>" ), INoted
{
	public bool IsFreed { get; private set; }

	protected override void Dispose( bool disposing )
	{
		IsFreed = true;
		base.Dispose( disposing );
	}
}

public sealed class NotedWriter : StringWriter, INoted
{
	public bool IsFreed { get; private set; }

	protected override void Dispose( bool disposing )
	{
		IsFreed = true;
		base.Dispose( disposing );
	}
}

public sealed class NotedHandler : HttpMessageHandler, INoted
{
	public bool IsFreed { get; private set; }

	protected override void Dispose( bool disposing )
	{
		IsFreed = true;
		base.Dispose( disposing );
	}

	protected override Task<HttpResponseMessage> SendAsync( HttpRequestMessage request, CancellationToken stop )
	{
		throw new NotSupportedException();
	}
}

public sealed class NotedContent() : ByteArrayContent( [] ), INoted
{
	public bool IsFreed { get; private set; }

	protected override void Dispose( bool disposing )
	{
		IsFreed = true;
		base.Dispose( disposing );
	}
}

public sealed class NotedSource() : EventSource( "noted" ), INoted
{
	public bool IsFreed { get; private set; }

	protected override void Dispose( bool disposing )
	{
		IsFreed = true;
		base.Dispose( disposing );
	}
}

public sealed class NotedBuffer : SafeBuffer
{
	public NotedBuffer() : base( true )
	{
		SetHandle( Marshal.AllocHGlobal( 64 ) );
		Initialize( 64 );
	}

	protected override bool ReleaseHandle()
	{
		Marshal.FreeHGlobal( handle );
		return true;
	}
}

public sealed class NotedThing : ICryptoTransform, IResourceReader, IServiceScope, IServiceProvider, INoted
{
	public bool IsFreed { get; private set; }
	public bool CanReuseTransform => true;
	public bool CanTransformMultipleBlocks => true;
	public int InputBlockSize => 1;
	public int OutputBlockSize => 1;
	public IServiceProvider ServiceProvider => this;

	public object? GetService( Type type )
	{
		return null;
	}

	public int TransformBlock( byte[] from, int start, int count, byte[] to, int place )
	{
		return count;
	}

	public byte[] TransformFinalBlock( byte[] from, int start, int count )
	{
		return [];
	}

	public IDictionaryEnumerator GetEnumerator()
	{
		return new Hashtable().GetEnumerator();
	}

	IEnumerator IEnumerable.GetEnumerator()
	{
		return GetEnumerator();
	}

	public void Close()
	{
		Dispose();
	}

	public void Dispose()
	{
		IsFreed = true;
	}
}

public sealed class OwnHandler( HttpMessageHandler inner ) : DelegatingHandler( inner );

public sealed class OwnProcessor( HttpMessageHandler inner ) : MessageProcessingHandler( inner )
{
	protected override HttpRequestMessage ProcessRequest( HttpRequestMessage request, CancellationToken stop )
	{
		return request;
	}

	protected override HttpResponseMessage ProcessResponse( HttpResponseMessage response, CancellationToken stop )
	{
		return response;
	}
}

public sealed class OwnAttachment : AttachmentBase
{
	public OwnAttachment( Stream inner ) : base( inner )
	{
	}

	public OwnAttachment( Stream inner, string type ) : base( inner, type )
	{
	}

	public OwnAttachment( Stream inner, ContentType type ) : base( inner, type )
	{
	}
}

public sealed class OwnAdapter( DbDataAdapter inner ) : DbDataAdapter( inner );

public sealed class BareAdapter : DbDataAdapter;

public sealed class OwnKey( IntPtr handle, SafeHandle inner ) : SafeNCryptHandle( handle, inner )
{
	protected override bool ReleaseNativeHandle()
	{
		return true;
	}
}

public sealed class OwnStream( Stream inner, bool isOpen ) : AuthenticatedStream( inner, isOpen )
{
	public override bool IsAuthenticated => false;
	public override bool IsMutuallyAuthenticated => false;
	public override bool IsEncrypted => false;
	public override bool IsSigned => false;
	public override bool IsServer => false;
	public override bool CanRead => false;
	public override bool CanSeek => false;
	public override bool CanWrite => false;
	public override long Length => 0;
	public override long Position { get; set; }

	public override void Flush()
	{
	}

	public override int Read( byte[] to, int start, int count )
	{
		return 0;
	}

	public override long Seek( long place, SeekOrigin from )
	{
		return 0;
	}

	public override void SetLength( long length )
	{
	}

	public override void Write( byte[] from, int start, int count )
	{
	}
}

public static class Trial
{
	private const BindingFlags All = BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Instance;
	private static readonly Dictionary<Type, Type> s_own = new()
	{
		[typeof( DelegatingHandler )] = typeof( OwnHandler ),
		[typeof( MessageProcessingHandler )] = typeof( OwnProcessor ),
		[typeof( AttachmentBase )] = typeof( OwnAttachment ),
		[typeof( DbDataAdapter )] = typeof( OwnAdapter ),
		[typeof( AuthenticatedStream )] = typeof( OwnStream ),
		[typeof( SafeNCryptHandle )] = typeof( OwnKey ),
	};
	private static readonly HashSet<object> s_over = new( ReferenceEqualityComparer.Instance );
	private static readonly List<object> s_live = [];
	private static readonly string s_file = Environment.ProcessPath!;
	private static byte[] s_certificate = [];
	private static string s_paper = "";

	private static byte[] SayText( Type outer )
	{
		using MemoryStream text = new();

		if ( outer.Name is "ResourceReader" or "ResourceSet" )
		{
			using ResourceWriter resources = new( text );
			resources.Generate();
			return text.ToArray();
		}
		if ( outer.Name == "ZipArchive" )
		{
			new ZipArchive( text, ZipArchiveMode.Create, true ).Dispose();
			return text.ToArray();
		}
		return Encoding.UTF8.GetBytes( "<a/>" + new string( ' ', 4096 ) );
	}

	private static Socket Connect()
	{
		using TcpListener host = new( System.Net.IPAddress.Loopback, 0 );
		Socket near = new( AddressFamily.InterNetwork, SocketType.Stream, ProtocolType.Tcp );

		host.Start();
		near.Connect( host.LocalEndpoint );
		return near;
	}

	private static SafePipeHandle Pipe( Type outer, string name )
	{
		if ( outer.Name.StartsWith( "Named", StringComparison.Ordinal ) && !OperatingSystem.IsWindows() )
		{
			Socket near = Connect();

			s_live.Add( near );
			return new SafePipeHandle( near.Handle, false );
		}
		if ( outer.Name.StartsWith( "Named", StringComparison.Ordinal ) )
		{
			NamedPipeServerStream one = new( "mtc" + Guid.NewGuid().ToString( "N" ) );

			s_live.Add( one );
			return one.SafePipeHandle;
		}
		AnonymousPipeServerStream pair = new( PipeDirection.Out );

		s_live.Add( pair );
		return name == "serverSafePipeHandle" ? pair.SafePipeHandle : pair.ClientSafePipeHandle;
	}

	private static SafeHandle GetKey( Type outer )
	{
		object one = Activator.CreateInstance( outer )!;

		s_live.Add( one );
		return (SafeHandle)outer.GetMethod( "DuplicateKeyHandle" )!.Invoke( one, [] )!;
	}

	private static SecureString Lock()
	{
		SecureString word = new();

		word.AppendChar( 'a' );
		return word;
	}

	private static CngAlgorithm GetAlgorithm( Type outer )
	{
		return outer.Name switch
		{
			"ECDiffieHellmanCng" => CngAlgorithm.ECDiffieHellmanP256,
			"ECDsaCng" => CngAlgorithm.ECDsaP256,
			_ => new CngAlgorithm( outer.Name[..^3] ),
		};
	}

	private static Component Watch( Component one )
	{
		one.Disposed += static ( sender, _ ) => s_over.Add( sender! );
		return one;
	}

	private static object Make( Type type, Type outer, string name )
	{
		return type.Name switch
		{
			"Stream" => new NotedStream( SayText( outer ) ),
			"TextReader" => new NotedReader(),
			"TextWriter" => new NotedWriter(),
			"HttpMessageHandler" => new NotedHandler(),
			"HttpContent" => new NotedContent(),
			"EventSource" => new NotedSource(),
			"SafeHandle" or "SafeBuffer" => new NotedBuffer(),
			"ICryptoTransform" or "IResourceReader" or "IServiceScope" => new NotedThing(),
			"SafeFileHandle" => File.OpenHandle( s_file ),
			"SafePipeHandle" => Pipe( outer, name ),
			"Socket" => Connect(),
			"SafeSocketHandle" => Connect().SafeHandle,
			"SafeEvpPKeyHandle" => GetKey( outer ),
			"IComponent" => Watch( new Component() ),
			"DataTable" => new DataTable( "a" ),
			"DataSet" => new DataSet(),
			"DataAdapter" or "DbDataAdapter" => Watch( new BareAdapter() ),
			"XmlReader" => new XmlTextReader( new StringReader( "<a/>" ) ),
			"Transaction" => new CommittableTransaction(),
			"SecureString" => Lock(),
			"X509Certificate" => X509CertificateLoader.LoadCertificate( s_certificate ),
			"CngKey" => CngKey.Create( GetAlgorithm( outer ) ),
			"WindowsIdentity" => WindowsIdentity.GetCurrent(),
			"ZstandardDictionary" => ZstandardDictionary.Create( SayText( outer ) ),
			"ZstandardDecoder" => new ZstandardDecoder(),
			"ZstandardEncoder" => new ZstandardEncoder(),
			_ => throw new NotSupportedException( "no value has the type " + type.FullName ),
		};
	}

	private static bool IsOver( Action use )
	{
		try
		{
			use();
			return false;
		}
		catch ( ObjectDisposedException )
		{
			return true;
		}
	}

	private static bool IsFreed( object one )
	{
		return one switch
		{
			INoted thing => thing.IsFreed,
			SafeHandle handle => handle.IsClosed,
			Socket socket => socket.SafeHandle.IsClosed,
			XmlReader reader => reader.ReadState == ReadState.Closed,
			X509Certificate paper => paper.Handle == IntPtr.Zero,
			WindowsIdentity person => person.AccessToken.IsClosed,
			Transaction change => IsOver( () => _ = change.IsolationLevel ),
			SecureString word => IsOver( () => word.Clear() ),
			CngKey key => IsOver( () => _ = key.KeySize ),
			ZstandardDecoder decoder => IsOver( decoder.Reset ),
			ZstandardEncoder encoder => IsOver( encoder.Reset ),
			ZstandardDictionary words => IsOver( () => new ZstandardEncoder( words ).Dispose() ),
			_ => s_over.Contains( one ),
		};
	}

	private static string GetText( string name )
	{
		return name switch
		{
			"mediaType" or "contentType" => "text/plain",
			"RowFilter" or "Sort" => "",
			"fileName" => s_paper,
			_ => s_file,
		};
	}

	private static object? Fill( ParameterInfo one, Type outer )
	{
		Type type = one.ParameterType;

		return type.Name switch
		{
			_ when Has( type ) => Make( type, outer, one.Name! ),
			_ when one.HasDefaultValue => one.DefaultValue,
			"String" => GetText( one.Name! ),
			"Int32" => one.Name!.EndsWith( "Log2", StringComparison.Ordinal ) ? 20 : 1024,
			"Func`1" => static () => 0.0,
			"Int64" => one.Name == "offset" ? 0L : 16L,
			"IntPtr" => (IntPtr)1,
			"Byte[]" => s_certificate,
			"Encoding" => Encoding.UTF8,
			"ContentType" => new ContentType( "text/plain" ),
			"XmlNameTable" => new NameTable(),
			"XmlNodeType" => XmlNodeType.Element,
			"FileAccess" => FileAccess.Read,
			"FileMode" => FileMode.Open,
			"PipeDirection" when outer.Name == "AnonymousPipeServerStream" => PipeDirection.Out,
			"PipeDirection" when outer.Name == "AnonymousPipeClientStream" => PipeDirection.In,
			"PipeDirection" => PipeDirection.InOut,
			"DataViewRowState" => DataViewRowState.CurrentRows,
			_ when type.IsValueType => Activator.CreateInstance( type ),
			_ => type.GetConstructor( [] )?.Invoke( [] ),
		};
	}

	private static string Try( ConstructorInfo made, int at, string word, bool value )
	{
		Type outer = made.DeclaringType!;

		try
		{
			ParameterInfo[] given = made.GetParameters();
			object?[] values = [.. given.Select( one => one.Name == word ? value : Fill( one, outer ) )];
			ConstructorInfo own = s_own.TryGetValue( outer, out Type? type )
				? type.GetConstructor( [.. given.Select( static one => one.ParameterType )] )! : made;
			object held = values[at]!;
			object thing = own.Invoke( values );

			if ( IsFreed( held ) )
			{
				return "freed in the constructor";
			}
			if ( thing is IDisposable one )
			{
				one.Dispose();
			}
			else
			{
				((IAsyncDisposable)thing).DisposeAsync().AsTask().Wait();
			}
			return IsFreed( held ) ? "freed" : "stays";
		}
		catch ( Exception error )
		{
			error = error is TargetInvocationException ? error.InnerException! : error;
			return error.GetType().Name + " " + error.Message.ReplaceLineEndings( " " );
		}
	}

	private static bool Has( Type type )
	{
		return !typeof( Task ).IsAssignableFrom( type ) && (typeof( IDisposable ).IsAssignableFrom( type )
			|| typeof( IAsyncDisposable ).IsAssignableFrom( type ));
	}

	private static ParameterInfo? FindWord( IEnumerable<ParameterInfo> given )
	{
		return given.FirstOrDefault( static one => Freeing.GetWord( one.Name! ) != Owner.None );
	}

	private static string Decide( ConstructorInfo made, bool isFirst, string other, bool value )
	{
		string word = FindWord( made.GetParameters() )?.Name ?? "";
		Owner owner = Freeing.Find( word, other,
			made.DeclaringType!.Namespace == Freeing.GetSpace( made.DeclaringType.Name ) );

		return !isFirst || owner == Owner.None ? "unknown"
			: owner == Owner.Outer && Freeing.IsOwned( word, value ) ? "freed" : "stays";
	}

	private static IEnumerable<string> Tell( ConstructorInfo made, string other )
	{
		ParameterInfo[] given = made.GetParameters();
		ParameterInfo? word = FindWord( given );
		int first = Array.FindIndex( given, static one => Has( one.ParameterType ) );
		string name = made.DeclaringType!.FullName + "( " + string.Join( ", ", given.Select(
			static one => one.ParameterType.Name + " " + one.Name ) ) + " )";

		for ( int at = first; at >= 0 && at < given.Length; at++ )
		{
			foreach ( bool value in Has( given[at].ParameterType ) ? new[] { false, true } : [] )
			{
				if ( word is not null || !value )
				{
					yield return string.Join( '\t', name, given[at].Name,
						word is null ? "" : word.Name + " " + value,
						Decide( made, at == first, other, value ), Try( made, at, word?.Name ?? "", value ) );
				}
			}
		}
	}

	private static Type[] Load( string path )
	{
		try
		{
			return Assembly.Load( Path.GetFileNameWithoutExtension( path ) ).GetExportedTypes();
		}
		catch ( Exception error ) when ( error is BadImageFormatException or FileNotFoundException
			or FileLoadException )
		{
			return [];
		}
	}

	private static void MakeCertificate( string path )
	{
		using ECDsa key = ECDsa.Create( ECCurve.NamedCurves.nistP256 );
		using X509Certificate2 paper = new CertificateRequest( "CN=a", key, HashAlgorithmName.SHA256 )
			.CreateSelfSigned( DateTimeOffset.UtcNow, DateTimeOffset.UtcNow.AddDays( 1 ) );

		s_certificate = paper.Export( X509ContentType.Cert );
		File.WriteAllBytes( path, s_certificate );
		s_paper = path;
	}

	public static void Main( string[] words )
	{
		string folder = Path.GetDirectoryName( typeof( object ).Assembly.Location )!;
		Type[] types = [.. Directory.GetFiles( folder, "*.dll" ).SelectMany( Load ).Where( Has ).Distinct()];
		List<string> lines = [];

		MakeCertificate( Path.ChangeExtension( words[0], ".cer" ) );
		new Random( int.Parse( words[1] ) ).Shuffle( types );
		foreach ( Type type in types )
		{
			ConstructorInfo[] list = [.. type.GetConstructors( All ).Where(
				static one => one.IsPublic || one.IsFamily || one.IsFamilyOrAssembly )];
			string other = FindWord( list.SelectMany( static one => one.GetParameters() ) )?.Name ?? "";

			lines.AddRange( list.SelectMany( one => Tell( one, other ) ) );
		}
		File.WriteAllLines( words[0], lines.Distinct().Order( StringComparer.Ordinal ) );
		Console.WriteLine( "done" );
	}
}
