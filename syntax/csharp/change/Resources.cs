// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Resources puts a count around each function that takes or gives a resource.

===============================================================================
*/

using System;
using System.Linq;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public sealed class Resources( SemanticModel model, Request request )
{
	private const string Take = "global::Toolchain.Probe.Take";
	private const string Give = "global::Toolchain.Probe.Give";
	private const string Count = "global::Toolchain.Probe.Count";

	public ExpressionSyntax Wrap( ExpressionSyntax node, ExpressionSyntax made )
	{
		string head = $"( \"{model.SyntaxTree.FilePath}\", {request.Kinds.IndexOf( "disposable" )}, ";
		string text = made.WithoutTrivia().ToFullString();
		ITypeSymbol? type = request.Kinds.Count > 0 ? model.GetTypeInfo( node ).Type : null;

		if ( type is null || Calls.IsBound( node ) )
		{
			return made;
		}
		if ( (node is BaseObjectCreationExpressionSyntax && type.IsReferenceType && IsDisposable( type ))
			|| (node is InvocationExpressionSyntax && request.Disposables.Contains( Calls.GetName( node ) )) )
		{
			text = $"{Take}<{type.ToDisplayString( SymbolDisplayFormat.FullyQualifiedFormat )}>{head}{text} )";
		}
		if ( IsGiven( node ) && type.IsReferenceType )
		{
			text = $"{Give}{head}{text} )";
		}
		return text.StartsWith( Take, StringComparison.Ordinal ) || text.StartsWith( Give, StringComparison.Ordinal )
			? Texts.Read( text, made ) : made;
	}

	public StatementSyntax WrapStatement( StatementSyntax node, StatementSyntax made )
	{
		ExpressionSyntax inner = ((ExpressionStatementSyntax)node).Expression;
		string name = Calls.GetName( inner );
		string kind = request.Pairs.FirstOrDefault( pair => pair.Value == name ).Key ?? "";
		int step = -1;

		if ( request.Kinds.Count == 0 )
		{
			return made;
		}
		if ( request.Pairs.ContainsKey( name ) )
		{
			(kind, step) = (name, 1);
		}
		if ( inner is AssignmentExpressionSyntax one && model.GetSymbolInfo( one.Left ).Symbol is IEventSymbol )
		{
			(kind, step) = ("event", one.IsKind( SyntaxKind.AddAssignmentExpression ) ? 1 : -1);
		}
		if ( kind.Length == 0 )
		{
			return made;
		}
		kind = $"\"{model.SyntaxTree.FilePath}\", {request.Kinds.IndexOf( kind )}";
		return Texts.ReadStatement( $"{{ {made.WithoutTrivia()} {Count}( {kind}, {step} ); }}", made );
	}

	private static bool IsDisposable( ITypeSymbol type )
	{
		return type.AllInterfaces.Any( one
			=> one.ToDisplayString() is "System.IDisposable" or "System.IAsyncDisposable" );
	}

	private static bool IsGiven( ExpressionSyntax node )
	{
		return node.Parent switch
		{
			MemberAccessExpressionSyntax { Parent: InvocationExpressionSyntax } one => one.Expression == node
				&& IsDispose( one.Name )
				&& node is not (BaseExpressionSyntax or ThisExpressionSyntax),
			ConditionalAccessExpressionSyntax { WhenNotNull: InvocationExpressionSyntax call } one
				=> one.Expression == node && call.Expression is MemberBindingExpressionSyntax inner
				&& IsDispose( inner.Name ),
			UsingStatementSyntax one => one.Expression == node,
			EqualsValueClauseSyntax { Parent.Parent.Parent: UsingStatementSyntax } => true,
			EqualsValueClauseSyntax { Parent.Parent.Parent: LocalDeclarationStatementSyntax one }
				=> one.UsingKeyword.IsKind( SyntaxKind.UsingKeyword ),
			_ => false,
		};
	}

	private static bool IsDispose( SimpleNameSyntax name )
	{
		return name.Identifier.Text is "Dispose" or "DisposeAsync";
	}
}
