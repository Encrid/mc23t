// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	ObjectRules checks where an object of D1 lives, and what a type with a base of
	others does.

	IsPassed  The body holds 1 call of a function of a different type of the
	          project. The base can do its part before or after it.

===============================================================================
*/

using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class ObjectRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		INamedTypeSymbol? type = report.Model.GetDeclaredSymbol( node )?.ContainingType;

		if ( IsKept( node, report ) )
		{
			report.Add( "D1", node, "an object of 1 piece of work: only a local variable of 1 function holds it" );
		}
		if ( type is not null && Places.IsFunction( node ) && Places.GetBody( node ) is SyntaxNode body
			&& Kinds.Find( type, report ) == Kind.Derived && !IsPassed( node, body, report ) )
		{
			report.Add( "base", node, $"'{Places.GetName( node )}' does more than 1 call of a function of ours" );
		}
	}

	public static void ReadType( TypeDeclarationSyntax node, INamedTypeSymbol type, Report report )
	{
		int fields = type.GetMembers().OfType<IFieldSymbol>().Count( one => !one.IsStatic );

		if ( Kinds.Find( type, report ) == Kind.Derived && fields > 1 )
		{
			report.Add( "base", node, $"'{type.Name}' has {fields} fields, and only its context can be one" );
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
		return node.Parent is EqualsValueClauseSyntax { Parent: VariableDeclaratorSyntax one }
			&& one.Parent?.Parent is LocalDeclarationStatementSyntax or UsingStatementSyntax;
	}

	private static bool IsPassed( SyntaxNode node, SyntaxNode body, Report report )
	{
		SyntaxNode?[] lines = body is BlockSyntax block ? [.. block.Statements.Select( GetValue )]
			: [((ArrowExpressionClauseSyntax)body).Expression];
		SyntaxNode?[] ours = [.. lines.Where( one => !IsBase( one, Places.GetName( node ) ) )];

		if ( node is ConstructorDeclarationSyntax )
		{
			return lines.All( one => one is AssignmentExpressionSyntax );
		}
		return ours.Length == 1 && lines.Length <= 2 && ours[0] is InvocationExpressionSyntax call
			&& report.Model.GetSymbolInfo( call ).Symbol is IMethodSymbol called
			&& called.Locations.Any( one => one.IsInSource )
			&& !SymbolEqualityComparer.Default.Equals( called.ContainingType,
				report.Model.GetDeclaredSymbol( node )?.ContainingType );
	}

	private static SyntaxNode? GetValue( StatementSyntax line )
	{
		return line switch
		{
			ReturnStatementSyntax one => one.Expression,
			ExpressionStatementSyntax one => one.Expression,
			_ => null,
		};
	}

	private static bool IsBase( SyntaxNode? node, string name )
	{
		return node is InvocationExpressionSyntax
		{ Expression: MemberAccessExpressionSyntax { Expression: BaseExpressionSyntax } called }
			&& called.Name.Identifier.Text == name;
	}
}
