// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Request is what a tool asks. The names of the files start at the folder where
	the program runs.

	Request  It takes memory.
	Calls    The calls that a test can refuse. The rows of 1 call follow each
	         other, in their order.

===============================================================================
*/

using System.Collections.Generic;

namespace Syntax;

public readonly record struct Result( string Call, string Key, string Value );

public sealed class Request
{
	public string Mode { get; init; } = "";
	public bool Program { get; init; }
	public int Jobs { get; init; } = 1;
	public List<string> Files { get; init; } = [];
	public HashSet<string> Written { get; init; } = [];
	public HashSet<string> Measured { get; init; } = [];
	public List<string> Kinds { get; init; } = [];
	public List<string> References { get; init; } = [];
	public HashSet<string> Libraries { get; init; } = [];
	public HashSet<string> Constructs { get; init; } = [];
	public HashSet<string> Disposables { get; init; } = [];
	public Dictionary<string, int> Limits { get; init; } = [];
	public List<Result> Calls { get; init; } = [];
	public Dictionary<string, string> Pairs { get; init; } = [];
}
