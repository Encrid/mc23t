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
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public sealed class Refusals( SemanticModel model, Request request )
{
	private const string Probe = "global::Toolchain.Probe.";

	public ExpressionSyntax Wrap( ExpressionSyntax node, ExpressionSyntax made )
	{
		string name = Calls.GetName( node );
		string text = made.WithoutTrivia().ToFullString();
		string tests = "";

		if ( !Calls.IsCall( node ) || !request.Calls.TryGetValue( name, out List<Result>? given ) )
		{
			return made;
		}
		if ( Calls.IsBound( node ) )
		{
			throw new NotSupportedException( $"{name} follows a ?. and one more member: divide the line" );
		}
		if ( Calls.IsVoid( model, node ) )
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
		return Texts.Read( $"({tests}{text})", made );
	}

	public StatementSyntax WrapStatement( StatementSyntax node, StatementSyntax made )
	{
		ExpressionSyntax inner = ((ExpressionStatementSyntax)node).Expression;
		string name = Calls.GetName( inner );
		string text = made.WithoutTrivia().ToFullString();

		if ( inner is AwaitExpressionSyntax || !Calls.IsCall( inner )
			|| !request.Calls.TryGetValue( name, out List<Result>? given ) )
		{
			return made;
		}
		if ( !Calls.IsVoid( model, inner ) )
		{
			return Texts.ReadStatement( $"_ = {text}", made );
		}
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
