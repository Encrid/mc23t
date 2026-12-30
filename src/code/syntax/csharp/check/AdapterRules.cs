// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	AdapterRules checks each class with a base of others: its members, its fields
	and its start values.

	IsDemanded  The member has `override`, or an attribute of the library.
	IsEmpty     Each statement is a call, and so can be the value that it
	            returns. Or the function only returns a constant.
	IsStart     A constructor gives constants and its own parameters. It can give
	            them to a function of the base.
	IsPlain     The arguments of a call decide nothing and calculate nothing.
	IsContext   A field with no mark of the library. Its type is a class
	            or a struct that comes from no library and not from .NET.

===============================================================================
*/

using System.Diagnostics;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class AdapterRules
{
	public static void Read( SyntaxNode node, Report report )
	{
		ISymbol? symbol = Places.IsFunction( node ) ? report.Model.GetDeclaredSymbol( node ) : null;

		if ( symbol?.ContainingType is not INamedTypeSymbol type || Kinds.Find( type, report ) != Kind.Derived )
		{
			return;
		}
		if ( !IsDemanded( (symbol as IMethodSymbol)?.AssociatedSymbol ?? symbol, report ) )
		{
			report.Add( "adapter", node, $"the library does not demand '{Places.GetName( node )}'" );
		}
		if ( Places.GetBody( node ) is SyntaxNode body && !IsEmpty( node, body, report ) )
		{
			report.Add( "adapter", node, $"'{Places.GetName( node )}' does more than calls" );
		}
	}

	public static void ReadType( TypeDeclarationSyntax node, INamedTypeSymbol type, Report report )
	{
		ILookup<bool, IFieldSymbol> fields = type.GetMembers().OfType<IFieldSymbol>().Where( one => !one.IsStatic )
			.ToLookup( one => IsMarked( one, report ) );

		if ( Kinds.Find( type, report ) != Kind.Derived )
		{
			return;
		}
		Debug.Assert( type.BaseType is not null, "such a class has a base" );
		if ( fields[false].Count() > 1 || !fields[false].All( one => IsContext( one.Type, report ) ) )
		{
			report.Add( "adapter", node, $"'{type.Name}' has a field with no mark that is not its 1 context" );
		}
		if ( fields[false].Select( GetStart ).Any( one => one is not null && !IsGiven( one, report ) )
			|| (node.BaseList?.Types.OfType<PrimaryConstructorBaseTypeSyntax>()
				.Any( one => !AreStarts( one.ArgumentList, report ) ) ?? false) )
		{
			report.Add( "adapter", node, $"'{type.Name}' starts with more than constants and its own parameters" );
		}
		if ( fields[true].Any( one => GetStart( one ) is not null ) )
		{
			report.Add( "adapter", node, $"'{type.Name}' has a marked field with a value: its constructor gives it" );
		}
	}

	private static bool IsMarked( IFieldSymbol field, Report report )
	{
		return Outside.IsMarked( field, report.Request )
			|| (field.AssociatedSymbol is ISymbol property && Outside.IsMarked( property, report.Request ));
	}

	private static bool IsDemanded( ISymbol symbol, Report report )
	{
		return symbol.IsOverride || symbol is IMethodSymbol { MethodKind: MethodKind.Constructor }
			|| Outside.IsMarked( symbol, report.Request );
	}

	private static bool IsContext( ITypeSymbol type, Report report )
	{
		INamespaceSymbol? place = type.ContainingNamespace;

		while ( place is { IsGlobalNamespace: false, ContainingNamespace.IsGlobalNamespace: false } )
		{
			place = place.ContainingNamespace;
		}
		return type is { TypeKind: TypeKind.Class or TypeKind.Struct, SpecialType: SpecialType.None }
			&& place?.Name != "System" && !Outside.Has( type, report.Request );
	}

	private static ExpressionSyntax? GetStart( IFieldSymbol field )
	{
		return (field.AssociatedSymbol ?? field).DeclaringSyntaxReferences.FirstOrDefault()?.GetSyntax() switch
		{
			VariableDeclaratorSyntax one => one.Initializer?.Value,
			PropertyDeclarationSyntax one => one.Initializer?.Value,
			_ => null,
		};
	}

	private static bool IsEmpty( SyntaxNode node, SyntaxNode body, Report report )
	{
		SyntaxNode?[] lines = body is BlockSyntax block ? [.. block.Statements.Select( GetValue )]
			: [((ArrowExpressionClauseSyntax)body).Expression];

		if ( node is ConstructorDeclarationSyntax maker )
		{
			return lines.All( one => IsStart( one, report ) )
				&& (maker.Initializer is null || AreStarts( maker.Initializer.ArgumentList, report ));
		}
		return (lines.Length == 1 && lines[0] is ExpressionSyntax value && IsConstant( value, report ))
			|| lines.All( one => one is InvocationExpressionSyntax && one.DescendantNodesAndSelf().All( IsPlain ) );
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

	private static bool IsConstant( ExpressionSyntax node, Report report )
	{
		return report.Model.GetConstantValue( node ).HasValue || node.IsKind( SyntaxKind.DefaultLiteralExpression );
	}

	private static bool IsStart( SyntaxNode? node, Report report )
	{
		return node switch
		{
			AssignmentExpressionSyntax one => one.IsKind( SyntaxKind.SimpleAssignmentExpression )
				&& IsGiven( one.Right, report ),
			InvocationExpressionSyntax one => AreStarts( one.ArgumentList, report )
				&& report.Model.GetSymbolInfo( one ).Symbol is IMethodSymbol { ContainingType: INamedTypeSymbol type }
				&& Outside.Has( type, report.Request ),
			_ => false,
		};
	}

	private static bool AreStarts( ArgumentListSyntax list, Report report )
	{
		return list.Arguments.All( one => IsGiven( one.Expression, report ) );
	}

	private static bool IsGiven( ExpressionSyntax node, Report report )
	{
		return IsConstant( node, report ) || report.Model.GetSymbolInfo( node ).Symbol is IParameterSymbol;
	}

	private static bool IsPlain( SyntaxNode node )
	{
		return node is not (BinaryExpressionSyntax or ConditionalExpressionSyntax or ConditionalAccessExpressionSyntax
			or AssignmentExpressionSyntax or LambdaExpressionSyntax
			or SwitchExpressionSyntax or IsPatternExpressionSyntax or InterpolationSyntax or RangeExpressionSyntax)
			&& (node is not PostfixUnaryExpressionSyntax || node.IsKind( SyntaxKind.SuppressNullableWarningExpression ))
			&& (node is not PrefixUnaryExpressionSyntax one || one.Operand is LiteralExpressionSyntax
				|| one.IsKind( SyntaxKind.IndexExpression ));
	}
}
