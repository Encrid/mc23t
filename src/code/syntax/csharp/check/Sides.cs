// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Sides pairs each part of a left side with its value: `(a, b) = (c, d)`. The
	left side of a loop can have parts too: `foreach ( var (a, b) in pairs )`.

	FindOwner   The assignment or the loop that sets this target.
	IsTarget    The name or the place of 1 part. A `_` in a declaration is none.
	FindValue   The value of a target. A value that is not written as a tuple
	            is the value of each part.
	FindStart   The value that the line of a declaration gives.
	FindTarget  The target of a value. It is the whole left side if that has no
	            part for the value.
	IsFor       The 2 parts have the same number in their tuples.
	GetDepth    The count of tuples around a part. The outer tuple has depth 0.
	GetNumber   The number of the part in the tuple of this depth, or None.

===============================================================================
*/

using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.CSharp;
using Microsoft.CodeAnalysis.CSharp.Syntax;

namespace Syntax;

public static class Sides
{
	private const int None = -1;

	private static bool IsTuple( SyntaxNode? node )
	{
		return node is TupleExpressionSyntax or ParenthesizedVariableDesignationSyntax;
	}

	private static SyntaxNode GetWhole( SyntaxNode part )
	{
		SyntaxNode whole = part;

		while ( whole.Parent is DeclarationExpressionSyntax or ArgumentSyntax { Parent: TupleExpressionSyntax }
			or ParenthesizedExpressionSyntax || IsTuple( whole.Parent ) )
		{
			whole = whole.Parent!;
		}
		return whole;
	}

	public static SyntaxNode? FindOwner( SyntaxNode target )
	{
		SyntaxNode whole = GetWhole( target );

		return whole.Parent switch
		{
			AssignmentExpressionSyntax one when one.Left == whole => one,
			ForEachVariableStatementSyntax one when one.Variable == whole => one,
			_ => null,
		};
	}

	public static bool IsTarget( SyntaxNode node )
	{
		return node is SingleVariableDesignationSyntax or (ExpressionSyntax
			and not (TupleExpressionSyntax or DeclarationExpressionSyntax or ParenthesizedExpressionSyntax))
			&& (node is not ExpressionSyntax || node.Parent is not DeclarationExpressionSyntax)
			&& FindOwner( node ) is not null;
	}

	private static int GetDepth( SyntaxNode part )
	{
		int depth = 0;

		for ( SyntaxNode? one = part.Parent; one is not (null or StatementSyntax or AssignmentExpressionSyntax);
			one = one.Parent )
		{
			depth += IsTuple( one ) ? 1 : 0;
		}
		return depth;
	}

	private static int GetNumber( SyntaxNode part, int depth )
	{
		int left = GetDepth( part ) - depth;
		SyntaxNode one = part;

		Debug.Assert( depth >= 0, "the outer tuple has depth 0" );
		while ( left > 0 )
		{
			left -= IsTuple( one.Parent ) ? 1 : 0;
			one = left > 0 ? one.Parent! : one;
		}
		return one.Parent switch
		{
			TupleExpressionSyntax tuple when one is ArgumentSyntax item => tuple.Arguments.IndexOf( item ),
			ParenthesizedVariableDesignationSyntax tuple when one is VariableDesignationSyntax item
				=> tuple.Variables.IndexOf( item ),
			_ => None,
		};
	}

	public static bool IsFor( ArgumentSyntax value, SyntaxNode target )
	{
		return value.Parent is TupleExpressionSyntax tuple && GetDepth( tuple ) is int depth
			&& GetDepth( target ) > depth && tuple.Arguments.IndexOf( value ) == GetNumber( target, depth );
	}

	public static ExpressionSyntax? FindValue( SyntaxNode target )
	{
		ExpressionSyntax? value = (FindOwner( target ) as AssignmentExpressionSyntax)?.Right;
		int most = GetDepth( target );
		int depth = 0;

		while ( value is ParenthesizedExpressionSyntax || (value is TupleExpressionSyntax && depth < most) )
		{
			if ( value is TupleExpressionSyntax tuple )
			{
				Debug.Assert( GetNumber( target, depth ) < tuple.Arguments.Count, "the 2 tuples have the same size" );
				value = tuple.Arguments[GetNumber( target, depth )].Expression;
				depth++;
			}
			else
			{
				value = ((ParenthesizedExpressionSyntax)value).Expression;
			}
		}
		return value;
	}

	public static ExpressionSyntax? FindStart( SyntaxNode? place )
	{
		return place switch
		{
			VariableDeclaratorSyntax one => one.Initializer?.Value,
			SingleVariableDesignationSyntax one => FindValue( one ),
			_ => null,
		};
	}

	public static SyntaxNode? FindTarget( ExpressionSyntax value )
	{
		SyntaxNode whole = GetWhole( value );
		SyntaxNode? target = whole.Parent is AssignmentExpressionSyntax set && set.Right == whole
			&& set.IsKind( SyntaxKind.SimpleAssignmentExpression ) ? GetInner( set.Left ) : null;
		int most = GetDepth( value );

		for ( int depth = 0; depth < most && IsTuple( target ); depth++ )
		{
			int number = GetNumber( value, depth );

			target = GetInner( target is TupleExpressionSyntax tuple ? tuple.Arguments[number].Expression
				: ((ParenthesizedVariableDesignationSyntax)target!).Variables[number] );
		}
		return target;
	}

	private static SyntaxNode GetInner( SyntaxNode node )
	{
		return node is DeclarationExpressionSyntax one ? one.Designation : node;
	}
}
