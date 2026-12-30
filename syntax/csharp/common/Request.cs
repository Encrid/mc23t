// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Request is what a tool asks. Files compile together, and only those in Written
	are read.

===============================================================================
*/

using System.Collections.Generic;

namespace Syntax;

public sealed record Result( string Key, string Value );

public sealed class Request
{
	public string Mode { get; init; } = "";
	public string Root { get; init; } = "";
	public string Tree { get; init; } = "";
	public bool Program { get; init; }
	public int Jobs { get; init; } = 1;
	public List<string> Files { get; init; } = [];
	public List<string> Written { get; init; } = [];
	public List<string> Measured { get; init; } = [];
	public List<string> Kinds { get; init; } = [];
	public List<string> References { get; init; } = [];
	public List<string> Libraries { get; init; } = [];
	public string Framework { get; init; } = "";
	public string Wrapper { get; init; } = "";
	public List<string> Constructs { get; init; } = [];
	public List<string> Disposables { get; init; } = [];
	public Dictionary<string, int> Limits { get; init; } = [];
	public Dictionary<string, List<Result>> Calls { get; init; } = [];
	public Dictionary<string, string> Pairs { get; init; } = [];
}
