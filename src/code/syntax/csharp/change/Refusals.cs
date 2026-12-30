// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Refusals lets a case make a call fail. It stops where the copy cannot say so.

===============================================================================
*/

using System;
using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Refusals
{
	private const string Probe = "global::Toolchain.Probe.";

	public static ExpressionSyntax Wrap( ExpressionSyntax node, ExpressionSyntax made, Report report )
	{
		string name = Calls.GetName( node );
		string tests = "";

		if ( !Calls.IsCall( node ) || !report.Request.Calls.TryGetValue( name, out List<Result>? given ) )
		{
			return made;
		}
		if ( Calls.IsBound( node ) )
		{
			throw new NotSupportedException( $"{name} follows a ?. and one more member: divide the line" );
		}
		if ( Calls.IsVoid( report.Model, node ) )
		{
			return node.Parent is ExpressionStatementSyntax
				? made : throw new NotSupportedException( $"{name} has no result, and is not a statement" );
		}
		for ( int at = 0; at < given.Count; at++ )
		{
			string value = given[at].Value == "null" ? "default!" : given[at].Value;

			if ( value.Length == 0 )
			{
				throw new NotSupportedException( $"{name} has a result, and its value is empty" );
			}
			tests += $"{GetTest( name, given, at )} ? {value} : ";
		}
		Debug.Assert( tests.Length > 0, name );
		return Texts.Read( $"({tests}{made.WithoutTrivia().ToFullString()})", made );
	}

	public static StatementSyntax WrapStatement( StatementSyntax node, StatementSyntax made, Report report )
	{
		ExpressionSyntax inner = ((ExpressionStatementSyntax)node).Expression;
		string name = Calls.GetName( inner );
		string text = made.WithoutTrivia().ToFullString();

		if ( inner is AwaitExpressionSyntax || !Calls.IsCall( inner )
			|| !report.Request.Calls.TryGetValue( name, out List<Result>? given ) )
		{
			return made;
		}
		if ( !Calls.IsVoid( report.Model, inner ) )
		{
			return Texts.ReadStatement( $"_ = {text}", made );
		}
		Debug.Assert( given.Count > 0, name );
		text = $"{{ {text} }}";
		for ( int at = given.Count - 1; at >= 0; at-- )
		{
			if ( !given[at].Value.StartsWith( "throw ", StringComparison.Ordinal ) )
			{
				throw new NotSupportedException( $"{name} has no result, and its value does not throw" );
			}
			text = $"if ( {GetTest( name, given, at )} ) {{ {given[at].Value}; }} else {text}";
		}
		return Texts.ReadStatement( $"{{ {text} }}", made );
	}

	private static string GetTest( string name, List<Result> given, int at )
	{
		return $"{Probe}{(at == 0 ? "Refuse" : "RefuseSame")}( \"{name}\", \"{given[at].Key}\" )";
	}
}
