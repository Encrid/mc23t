// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	CodeRules checks S1, D7 and AV1562 in the code of the functions.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class CodeRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		string construct = node.GetType().Name.Replace( "Syntax", "", System.StringComparison.Ordinal );

		if ( !report.Request.Constructs.Contains( construct ) )
		{
			report.Add( "S1", node, $"the construct {construct} is not in the list of the guide" );
		}
		if ( node is ParameterSyntax one )
		{
			CheckParameter( one, report );
		}
		CheckCopy( node, report );
	}

	private static void CheckParameter( ParameterSyntax node, Report report )
	{
		ITypeSymbol? type = report.Model.GetDeclaredSymbol( node )?.Type;
		string owner = Places.GetName( node.Parent?.Parent );

		if ( node.Modifiers.Any( SyntaxKind.RefKeyword ) && !DataRules.IsRow( type ) )
		{
			report.Add( "AV1562", node, "ref is only for a data struct" );
		}
		if ( node.Modifiers.Any( SyntaxKind.OutKeyword )
			&& !owner.StartsWith( "Try", System.StringComparison.Ordinal ) )
		{
			report.Add( "AV1562", node, "out is only for a function whose name starts with Try" );
		}
	}

	private static void CheckCopy( SyntaxNode node, Report report )
	{
		if ( node is ForEachStatementSyntax { Type: not RefTypeSyntax } loop
			&& DataRules.IsRow( report.Model.GetForEachStatementInfo( loop ).ElementType ) )
		{
			report.Add( "D7", node, "the loop copies each row: write 'ref' or 'ref readonly'" );
		}
		if ( node is VariableDeclaratorSyntax { Initializer.Value: ElementAccessExpressionSyntax value }
			&& DataRules.IsRow( report.Model.GetTypeInfo( value ).Type ) )
		{
			report.Add( "D7", node, "the variable is a copy of the row: write 'ref'" );
		}
	}
}
