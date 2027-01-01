// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	ObjectRules checks where an object of D1 lives.

	IsLocal  A declaration gives it to a local variable, also as 1 part of a tuple.

===============================================================================
*/

using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class ObjectRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		if ( IsKept( node, report ) )
		{
			report.Add( "D1 an object of 1 piece of work: only a local variable of 1 function holds it", node );
		}
	}

	private static bool IsKept( SyntaxNode node, Report report )
	{
		SemanticModel model = report.Model;

		return node switch
		{
			VariableDeclaratorSyntax { Parent.Parent: FieldDeclarationSyntax } => Kinds.HoldsWork(
				(model.GetDeclaredSymbol( node ) as IFieldSymbol)?.Type, report ),
			PropertyDeclarationSyntax one => Kinds.HoldsWork( model.GetTypeInfo( one.Type ).Type, report ),
			MethodDeclarationSyntax one => Kinds.HoldsWork( model.GetTypeInfo( one.ReturnType ).Type, report ),
			LocalFunctionStatementSyntax one => Kinds.HoldsWork( model.GetTypeInfo( one.ReturnType ).Type, report ),
			ParameterSyntax one => IsHeld( one ) && Kinds.HoldsWork( model.GetDeclaredSymbol( one )?.Type, report ),
			BaseObjectCreationExpressionSyntax one => !IsLocal( one )
				&& Kinds.HoldsWork( model.GetTypeInfo( node ).Type, report ),
			_ => false,
		};
	}

	private static bool IsHeld( ParameterSyntax node )
	{
		return node.Parent?.Parent is TypeDeclarationSyntax || node.Modifiers.Any( SyntaxKind.OutKeyword )
			|| node.Modifiers.Any( SyntaxKind.RefKeyword );
	}

	private static bool IsLocal( BaseObjectCreationExpressionSyntax node )
	{
		return (node.Parent is EqualsValueClauseSyntax { Parent: VariableDeclaratorSyntax one }
			&& one.Parent?.Parent is LocalDeclarationStatementSyntax or UsingStatementSyntax)
			|| (Sides.FindTarget( node ) is SingleVariableDesignationSyntax part && Sides.FindValue( part ) == node);
	}
}
