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
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class AdapterRules
{
	private const string Start = "adapter '{name}' starts with more than constants and its own parameters";

	public static void Read( SyntaxNode node, Report report )
	{
		ISymbol? symbol = Places.IsFunction( node ) ? report.Model.GetDeclaredSymbol( node ) : null;

		if ( symbol?.ContainingType is not INamedTypeSymbol type || Kinds.Find( type, report ) != Kind.Derived )
		{
			return;
		}
		if ( !IsDemanded( (symbol as IMethodSymbol)?.AssociatedSymbol ?? symbol, report ) )
		{
			report.Add( "adapter the library does not demand '{name}'", node, Places.GetName( node ) );
		}
		if ( Places.GetBody( node ) is SyntaxNode body && !IsEmpty( node, body, report ) )
		{
			report.Add( "adapter '{name}' does more than calls", node, Places.GetName( node ) );
		}
	}

	public static void ReadType( TypeDeclarationSyntax node, INamedTypeSymbol type, Report report )
	{
		int plain = 0;

		if ( Kinds.Find( type, report ) != Kind.Derived )
		{
			return;
		}
		Debug.Assert( type.BaseType is not null, "such a class has a base" );
		foreach ( ISymbol member in type.GetMembers() )
		{
			if ( member is IFieldSymbol { IsStatic: false } field )
			{
				plain += IsMarked( field, report ) ? 0 : 1;
				ReadField( node, field, report );
			}
		}
		if ( plain > 1 )
		{
			report.Add( "adapter '{name}' has more than 1 field with no mark, and 1 context is the most", node,
				type.Name );
		}
		foreach ( BaseTypeSyntax one in node.BaseList?.Types ?? default )
		{
			if ( one is PrimaryConstructorBaseTypeSyntax made && !AreStarts( made.ArgumentList.Arguments, report ) )
			{
				report.Add( Start, node, type.Name );
			}
		}
	}

	private static void ReadField( TypeDeclarationSyntax node, IFieldSymbol field, Report report )
	{
		ExpressionSyntax? start = GetStart( field );
		bool isMarked = IsMarked( field, report );

		Debug.Assert( !field.IsStatic, "a static value belongs to no object" );
		if ( !isMarked && !IsContext( field.Type, report ) )
		{
			report.Add( "adapter '{name}' has no mark of the library, and is no context", node, field.Name );
		}
		if ( !isMarked && start is not null && !IsGiven( start, report ) )
		{
			report.Add( Start, node, field.ContainingType.Name );
		}
		if ( isMarked && start is not null )
		{
			report.Add( "adapter '{name}' has a mark and a value: the constructor gives the value", node, field.Name );
		}
	}

	private static bool IsEmpty( SyntaxNode node, SyntaxNode body, Report report )
	{
		Debug.Assert( Places.GetBody( node ) == body, "the body is of this function" );
		if ( node is ConstructorDeclarationSyntax maker && maker.Initializer is ConstructorInitializerSyntax first
			&& !AreStarts( first.ArgumentList.Arguments, report ) )
		{
			return false;
		}
		if ( body is ArrowExpressionClauseSyntax { Expression: ExpressionSyntax value } )
		{
			return IsConstant( value, report ) || IsLineEmpty( node, value, report );
		}
		foreach ( StatementSyntax line in ((BlockSyntax)body).Statements )
		{
			if ( !IsLineEmpty( node, GetValue( line ), report ) && !IsConstantOnly( (BlockSyntax)body, report ) )
			{
				return false;
			}
		}
		return true;
	}

	private static bool IsConstantOnly( BlockSyntax body, Report report )
	{
		return body.Statements.Count == 1 && GetValue( body.Statements[0] ) is ExpressionSyntax value
			&& IsConstant( value, report );
	}

	private static bool IsLineEmpty( SyntaxNode node, SyntaxNode? line, Report report )
	{
		if ( line is not InvocationExpressionSyntax || node is ConstructorDeclarationSyntax )
		{
			return node is ConstructorDeclarationSyntax && IsStart( line, report );
		}
		report.Job.Parts.Start( line );
		while ( report.Job.Parts.TryNext( out SyntaxNode? one ) )
		{
			if ( !IsPlain( one ) )
			{
				return false;
			}
		}
		return true;
	}

	private static bool AreStarts( SeparatedSyntaxList<ArgumentSyntax> list, Report report )
	{
		foreach ( ArgumentSyntax one in list )
		{
			if ( !IsGiven( one.Expression, report ) )
			{
				return false;
			}
		}
		return true;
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
		return Places.GetSyntax( field.AssociatedSymbol ?? field ) switch
		{
			VariableDeclaratorSyntax one => one.Initializer?.Value,
			PropertyDeclarationSyntax one => one.Initializer?.Value,
			_ => null,
		};
	}

	private static ExpressionSyntax? GetValue( StatementSyntax line )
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
				&& (one.Right is TupleExpressionSyntax pairs ? AreStarts( pairs.Arguments, report )
					: IsGiven( one.Right, report )),
			InvocationExpressionSyntax one => AreStarts( one.ArgumentList.Arguments, report )
				&& report.Model.GetSymbolInfo( one ).Symbol is IMethodSymbol { ContainingType: INamedTypeSymbol type }
				&& Outside.Has( type, report.Request ),
			_ => false,
		};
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
