// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Answer is what the program gives back.

	Rows     The branches of a changed copy, or what a rule wants to tell a tool.
	Uses     Which file uses which.
	Outside  Which file uses which library of the outside.

===============================================================================
*/

using System.Collections.Generic;

namespace Syntax;

public readonly record struct Fault( string Path, int Line )
{
	public string Rule { get; init; } = "";
	public string What { get; init; } = "";
}

public readonly record struct Row( string Path, string Kind, int Line )
{
	public int Col { get; init; }
}

public readonly record struct Use( string Path, string Other );

public sealed class Answer
{
	public List<Fault> Faults { get; } = [];
	public List<Row> Rows { get; } = [];
	public List<Use> Uses { get; } = [];
	public List<Use> Outside { get; } = [];

	public void Join( Answer other )
	{
		Faults.AddRange( other.Faults );
		Rows.AddRange( other.Rows );
		Uses.AddRange( other.Uses );
		Outside.AddRange( other.Outside );
	}
}
