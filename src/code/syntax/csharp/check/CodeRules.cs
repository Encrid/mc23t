// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	CodeRules checks S1, D7 and AV1562 in the code of the functions.

	IsListed  The name of the compiler for a construct, with no `Syntax` at its
	          end.

===============================================================================
*/

using System;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class CodeRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( !IsListed( node.GetType().Name, report.Request ) )
		{
			report.Add( "S1 the construct {name} is not in the list of the guide", node, node.GetType().Name );
		}
		if ( node is ParameterSyntax one )
		{
			CheckParameter( one, report );
		}
		CheckCopy( node, report );
	}

	private static bool IsListed( string name, Request request )
	{
		int end = name.EndsWith( "Syntax", StringComparison.Ordinal ) ? name.Length - "Syntax".Length : name.Length;

		return request.Constructs.GetAlternateLookup<ReadOnlySpan<char>>().Contains( name.AsSpan( 0, end ) );
	}

	private static void CheckParameter( ParameterSyntax node, Report report )
	{
		ITypeSymbol? type = report.Model.GetDeclaredSymbol( node )?.Type;
		string owner = Places.GetName( node.Parent?.Parent );

		if ( node.Modifiers.Any( SyntaxKind.RefKeyword ) && !DataRules.IsRow( type ) )
		{
			report.Add( "AV1562 ref is only for a data struct", node );
		}
		if ( node.Modifiers.Any( SyntaxKind.OutKeyword ) && !owner.StartsWith( "Try", StringComparison.Ordinal ) )
		{
			report.Add( "AV1562 out is only for a function whose name starts with Try", node );
		}
	}

	private static void CheckCopy( SyntaxNode node, Report report )
	{
		if ( node is ForEachStatementSyntax { Type: not RefTypeSyntax } loop
			&& DataRules.IsRow( report.Model.GetForEachStatementInfo( loop ).ElementType ) )
		{
			report.Add( "D7 the loop copies each row: write 'ref' or 'ref readonly'", node );
		}
		if ( node is VariableDeclaratorSyntax { Initializer.Value: ElementAccessExpressionSyntax value }
			&& DataRules.IsRow( report.Model.GetTypeInfo( value ).Type ) )
		{
			report.Add( "D7 the variable is a copy of the row: write 'ref'", node );
		}
	}
}
