// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Job is what 1 thread needs to read files: its answer, and the tables that each
	file uses again.

	Job    It takes memory.
	Nodes  The walk through a whole file, with its directives.
	Parts  The walk through a part of the file, while the other one goes on.

===============================================================================
*/

namespace Syntax;

public sealed class Job
{
	public Job( Request request )
	{
		Request = request;
		Draft = new( request, Answer );
		Copier = new( Draft );
	}

	public Request Request { get; }
	public Copier Copier { get; }
	public Draft Draft { get; }
	public Answer Answer { get; } = new();
	public Walk Nodes { get; } = new( isDeep: true );
	public Walk Parts { get; } = new( isDeep: false );
	public TypeParts Types { get; } = new();
}
