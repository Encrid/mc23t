// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

/*
===============================================================================

	Draft writes 1 changed copy at a time: the text of the source, with parts
	between it. The places in the source only go forward.

	Draft    It takes memory.
	Numbers  The number of each branch of the file.
	NamePart  1 part of the name of a type: a text, or a type whose name is not
	         written yet. The table has the last part first.
	Types    What is left of the name of a type, and Ranks is its arrays:
	         TypeNames.
	Names    What is left of the names of a place: CallPlaces.
	SayAt    All text before the place, and then the part.
	SayKind  The first arguments of each call that counts. So the draft knows
	         that the copy counts, and nothing has to find it in the text.
	Length   The place in all copies where the next part goes.
	AddAsked  The part from start to the end is the place of the call.
	Refuse   No copy can have this form of the code, so the run stops with the
	         place where the copy is.
	Skip     The text up to the place does not come into the copy.

===============================================================================
*/

using System.Collections.Generic;
using System.Diagnostics;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.Text;

namespace Syntax;

public readonly record struct NamePart( string Text, ITypeSymbol? Type );

public sealed class Draft( Request request, Answer answer )
{
	private int _at;

	public Request Request => request;
	public SemanticModel Model { get; private set; } = null!;
	public string Path => Model.SyntaxTree.FilePath;
	public bool Counts { get; private set; }
	public int Length => answer.Written.Length;
	public Dictionary<SyntaxNode, int> Numbers { get; } = [];
	public Stack<NamePart> Types { get; } = [];
	public Stack<int> Ranks { get; } = [];
	public Stack<string> Names { get; } = [];

	public void Start( SemanticModel model )
	{
		Model = model;
		Counts = false;
		Numbers.Clear();
		_at = 0;
	}

	public bool IsBefore( int place )
	{
		return _at <= place;
	}

	public void Say( string text )
	{
		answer.Written.Add( text );
	}

	public void Say( int number )
	{
		answer.Written.AddNumber( number );
	}

	public void CopyTo( int place )
	{
		Debug.Assert( IsBefore( place ), "the walk goes forward" );
		answer.Written.AddPart( Model.SyntaxTree.GetText(), TextSpan.FromBounds( _at, place ) );
		_at = place;
	}

	public void SayAt( int place, string text )
	{
		CopyTo( place );
		Say( text );
	}

	public void SayKind( string kind )
	{
		Debug.Assert( Request.Kinds.Contains( kind ), kind );
		Counts = true;
		Say( "( \"" );
		Say( Path );
		Say( "\", " );
		Say( Request.Kinds.IndexOf( kind ) );
	}

	public void AddAsked( int start, string call )
	{
		Debug.Assert( start < Length, "a place has a text" );
		answer.Asked.Add( new Asked( start, Length, call ) );
	}

	public void Refuse( string what, string name )
	{
		int line = Model.SyntaxTree.GetLineSpan( new TextSpan( _at, 0 ) ).StartLinePosition.Line + 1;

		answer.Faults.Add( new Fault( Path, what, line ) { Name = name } );
	}

	public void Skip( int place )
	{
		Debug.Assert( IsBefore( place ), "the walk goes forward" );
		_at = place;
	}
}
