// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Readers reads the files with 1 job for each thread. The check of 51 files took
	2.10 s with 1 thread, 1.72 s with 4 and 1.61 s with 16. These are the middle
	times of 7 runs, and each one has the start and the compiler in it.

	Readers  It takes memory.
	Open     It takes memory.
	Close    The answers come in the order in which the threads end. The tools
	         sort what they find.

===============================================================================
*/

using System;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;

namespace Syntax;

public sealed class Readers
{
	private readonly CSharpCompilation _whole;
	private readonly Request _request;
	private readonly Lock _gate = new();
	private readonly ParallelOptions _threads;
	private readonly Func<Job> _open;
	private readonly Func<int, ParallelLoopState, Job, Job> _read;
	private readonly Action<Job> _close;

	public Readers( CSharpCompilation whole, Request request )
	{
		_whole = whole;
		_request = request;
		_threads = new() { MaxDegreeOfParallelism = request.Jobs };
		_open = Open;
		_read = Read;
		_close = Close;
	}

	public Answer Answer { get; } = new();

	public void ReadAll()
	{
		bool isWhole = Parallel.For( 0, _whole.SyntaxTrees.Length, _threads, _open, _read, _close ).IsCompleted;

		Debug.Assert( isWhole, "each file is read" );
	}

	private Job Open()
	{
		return new( _request );
	}

	private Job Read( int at, ParallelLoopState state, Job job )
	{
		SyntaxTree tree = _whole.SyntaxTrees[at];

		if ( _request.Written.Contains( tree.FilePath ) && !state.IsStopped )
		{
			FileReader.Read( new Report( _whole.GetSemanticModel( tree ), job ) );
		}
		return job;
	}

	private void Close( Job job )
	{
		using ( _gate.EnterScope() )
		{
			Answer.Join( job.Answer );
		}
	}
}
