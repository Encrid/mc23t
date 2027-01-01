# Coding style of C#

This page gives the rules for the C# 15 code of a project. `code.md` gives the rules for all languages.

Each rule names its check, or tells that a person checks it. The toolchain runs the checks.
A project adds its own rules with `[csharp] rules`, for example what a library refuses.

## The base

| Part | Source |
| --- | --- |
| The rules `AV` | The C# Coding Guidelines of Aviva Solutions: https://csharpcodingguidelines.com. The section *The rules AV* tells which ones are kept. |
| The layout, L1 | The settings of the toolchain for `dotnet format`. |
| The rules `D` | Data-oriented design. Each rule gives its reason. |
| The rule `S1` | The constructs of the language that the code can use. |
| The rules `N` | The newer spellings of C# 15. |

The published guide is for object-oriented code. Where it conflicts with a rule `D`, the rule `D` wins.

## Data-oriented design

The rules on the data are in `code.md`, *Data*. This section gives their form in C#.

This table gives the time for 1 object, in nanoseconds: its position moves and its life goes down.
It was measured with .NET on one Windows machine, after a warm-up.

| Objects | Class in a set | Class in a set, mixed order | Row of 96 bytes | Row of 28 bytes | Row copied from a `List` and back | 1 array for each field |
| --- | --- | --- | --- | --- | --- | --- |
| 100 | 1.33 | 1.32 | 0.70 | 0.65 | 1.37 | 0.91 |
| 1000 | 1.79 | 1.80 | 0.66 | 0.67 | 1.37 | 0.96 |
| 10000 | 1.86 | 2.25 | 1.20 | 0.64 | 1.42 | 0.77 |
| 100000 | 1.99 | 3.62 | 0.81 | 0.64 | 1.45 | 0.80 |

### D1 - The kinds of type

Each type is one of these kinds. No other kind exists:

| Kind | Form | Purpose |
| --- | --- | --- |
| Row | `public struct Decay` | The data of 1 object. |
| Value | `public readonly record struct DecayId` | A small value that never changes, such as an identifier. |
| Table | `public sealed class DecayTable` | Holds a collection, or the objects of a library. |
| Rules | `public static class DecayRules` | Functions that read and change rows. |
| Fixed object | `public sealed class DecayStep` | Holds what its functions need, for example its tables. No field changes after the constructor. |
| Object of 1 piece of work | `public sealed class DecayReader` | Has fields that change, for example a place in a text. |
| Class of an adapter | `public sealed class DecayEvents( DecayTable table ) : Events` | `code.md`, *The adapter of a library*. |
| Set of names | `public enum DecayKind` | The names of a small set of numbers. |

A class with fields that change and no collection is an object of 1 piece of work. It is made as the start value of a local variable, and it ends in that function.
No field, no property and no result of a function holds it.

Check: `csharp_style`.

### D2 - The contents of a row

A row holds only public fields. It has no function, no property and no constructor. No code compares 2 rows.
A field is no reference at all: `code.md`, *A row owns no memory*.

Reason: the collector does not read a row with no reference.
Check: `csharp_style`. It takes the size of a row from .NET.

This code obeys the rule:

```csharp
public struct Decay
{
	public Vector3 Position;
	public float Life;
}
```

This code breaks the rule:

```csharp
public struct Decay
{
	public string Name;
	private float _life;
	public float Life => _life;
}
```

### D4 - The table

The array of the rows is the start value of a private field. `Add` asserts that there is room, or calls `Array.Resize` with 2 times the length.
A reference to an object of a library is in a second array of the table, at the same index.

Check: a person. `csharp_style` finds an array that grows by a number of rows.

```csharp
public sealed class DecayTable
{
	private readonly Decay[] _rows = new Decay[1024];
	private int _count;

	public Span<Decay> Rows => _rows.AsSpan( 0, _count );

	public void Add( in Decay row )
	{
		Assert.True( _count < _rows.Length );
		_rows[_count] = row;
		_count++;
	}

	public void RemoveAt( int at )
	{
		Assert.True( at >= 0 && at < _count );
		_count--;
		_rows[at] = _rows[_count];
	}
}
```

### D5 - The access to the rows

A table gives its rows as a `Span`. Rules take a `Span`, and never the table.
Use `ReadOnlySpan` when the function changes nothing.
Keep 1 array of rows, and not 1 array for each field.

Reason: a `Span` is a view with no copy, and a test can make one from any array.
In the table above, 1 array for each field is not faster than small rows when the loop reads all the fields.
It wins when the loop reads few of the fields, or uses the wide vector instructions.
Check: a person.

### D6 - The reference to a row

The identifier of a row is a type of its own. So is the identifier of an object of a library, for example `FontId`.
`code.md`, *A reference that is kept is an identifier*, tells when it has a version.

Check: a person. The compiler refuses a `Span` in a field of a class.

```csharp
public readonly record struct DecayId( int Place, int Version );
```

### D7 - No copy of a row

Change a row in its place. A loop uses `ref` or `ref readonly`, and a variable of a row is a `ref`.
A name with `ref` or `in` is still the row in its place. So a variable that takes its value is a copy, and a name in a pattern is a copy too.

A name for 1 part of a tuple is a copy too, in `(Decay row, int count) = (rows[0], 1)` and in a loop.
A value with its own `Deconstruct`, such as the pair of a `Dictionary`, gives its parts as results of a function. Those are no copies.

A field is a place too, if its object is one.

Each reason for a copy has a form with no copy of the row:

- The code reads or changes the row: name it with `ref` or `ref readonly`.
- The code needs an old value, for example to compare it after a change: copy only the field that it needs.
- The code makes a new row from another one: write it with `with`, or put the values in the place of the new row. A `with` that changes no field is a copy.

A function takes 1 row as `ref` when it changes the row, and as `in` or as a value when it only reads the row.
`ref` is allowed only for a row. `out` is allowed only in a function whose name starts with `Try`.

Reason: a change of a copy is lost with no message. A copy out and back takes 2 times as long: 1.42 ns and 0.64 ns in the table above.
Check: `csharp_style`.

This code obeys the rule:

```csharp
foreach ( ref Decay row in rows )
{
	row.Life -= seconds;
}

float before = rows[0].Life;

rows[0].Life -= seconds;
bool hasChanged = before > rows[0].Life;

rows[0] = s_zero with { Life = 5 };
```

This code breaks the rule:

```csharp
Decay row = rows[0];
row.Life -= seconds;
```

### D8 - The state

State is only in an object, for example a table. No `static` field and no `static` property can change.
With `readonly`, the field stays the same, but an array, a list or an object in it can still change. So this is state too.

A static value holds only what never changes: a text, a number, an `enum`, a frozen or an immutable collection, and a structure of these.
Of the other types of .NET, these never change: `Regex`, `SearchValues`, `CompositeFormat`, `StringComparer`, `Type`, `Uri`, `Version` and `BigInteger`.

`AppContext.SetData`, `AppContext.SetSwitch`, `AppDomain.SetData`, `Thread.SetData` and `Environment.SetEnvironmentVariable` are state too.
They keep a value of the caller in a place of .NET that all other code can read later.

A table of constants is a property with `=>` that gives a `ReadOnlySpan<T>`, or a frozen or an immutable collection:

```csharp
private static readonly FrozenSet<string> Known = FrozenSet.Create( "first", "second" );

private static ReadOnlySpan<int> Steps => [1, 2, 4];
```

`coding_style.md`, G4, names the 1 case for code of the tools.

Rules get each value as a parameter, also the time: they never read a clock, a file or an input.

Reason: the result of a function depends only on what the reader sees in the call. Thus a test needs no other state.
Check: `csharp_style` finds a static value that can change. A person checks what the rules read.

### D11 - The states of a row

The states that exclude each other are an `enum`. The facts that do not are an `enum` with `[Flags]`.
`code.md`, *A row has at most 1 flag*, gives the rule.
Check: `csharp_style`.

### D12 - The removal of rows

This loop removes rows, and starts at the end:


```csharp
for ( int at = table.Rows.Length - 1; at >= 0; at-- )
{
	if ( table.Rows[at].Life <= 0.0f )
	{
		table.RemoveAt( at );
	}
}
```

### D14 - The threads

The code runs on 1 thread. A second thread needs a measure of both forms, in the header of the file.

Reason: with 100 objects, threads were 15 times slower than 1 thread. They were faster from 10000 objects.
Check: a person.

### D20 - What takes memory

`code.md`, *Memory has an owner, and no loop takes it*, holds for each object that the collector frees. These forms take one:

| Form | The repair |
| --- | --- |
| A text: `a + b`, `$"{a}"`, `ToString`, `text[1..]` | A `ReadOnlySpan<char>` for a part. `TryFormat`, or a `StringBuilder` that the object owns, for a new text. |
| `new` of a class or an array, and a collection in brackets | A field of the object. |
| A function of others that gives a text or a collection, also a lazy one | A plain loop over the items. Or the object holds the result, made 1 time. |
| A lambda that uses a variable from outside of it | A `static` lambda that gets the value as a parameter. |
| A function of an object as a delegate | A delegate in a field. |
| A structure that is given as `object` or as an interface | A type parameter. |
| `foreach` over an interface such as `IEnumerable` | The type of the collection itself, or an array. |

- `Main` and a `[ModuleInitializer]` are the start of the program, and can take memory.
- A new object with no items is a piece of work of its own, also in 1 function: a file that is open, for example. It is in no loop.
- The header names the class for its constructor and its start values.

Check: `csharp_style`. The compiler does not show 2 things, and a person looks for them:

- the memory that a function of others takes and frees by itself,
- an object of others with no items that a call or a property gives. It can be new or old.

### D15 - No event, delegate or interface

No code declares an event, a delegate or an interface. The events of a library come as rows of a table.

Reason: an event runs unknown code at an unknown time. A row shows what waits, and the code shows when it is read.
Check: S1.

### D16 - No base of our own

No class and no member is `virtual` or `abstract`, and each class is `sealed`. `code.md`, *The adapter of a library*, tells when a class has a base.

Reason: a call then always names the code that runs. Different kinds of object are different tables.
Check: `csharp_style`.

### D18 - The assertions

A function with more than 7 statements is long, so it has a call of `Assert`: `code.md`, *Assertions*.
Check: `csharp_style`. A setting gives the limit.

### D19 - The layers

The code is in layers, 1 folder each. A layer uses only itself and the layers below it, and has 1 concern.
Code that serves 2 concerns is divided, and each part goes to its layer.
The project names its layers in a table: the concern of each one, and what it never knows.

The adapter of a library is 1 folder: `code.md`, *The adapter of a library*. It holds no word of the project.
A type of the outside that holds only numbers is a value. Each layer can use it, for example a vector.

Reason: a change of the library then touches 1 folder, and a layer can be tested with no layer above it.
Source: "Normally upper layers depend on lower layers, but not vice versa", by Jason Gregory: https://www.routledge.com/rsc/downloads/K15874_sample.pdf.
Check: `layers` and `outside_libraries`.

## The language

### S1 - The constructs of the language

The code uses only the constructs of a list in the settings of the toolchain. The list has the names of the compiler, so no construct is forgotten: a new one is a fault until a person adds it.
These are not in the list:

| Construct | Reason |
| --- | --- |
| `unsafe`, pointers, `fixed`, function pointers, `__makeref` | A wrong address breaks the memory. Code that needs them is in C. |
| `lock` | The code has 1 thread: D14. |
| `interface`, `delegate`, `event`, `union` | D15 and D16. |
| Local functions, and `delegate { }` | AV1150. A lambda is enough for a function of 1 expression. |
| `goto` and labels | The order of the lines is the order of the work. |
| `from ... select` | AV2220. |
| `yield` | It makes an object, and runs later than the call. |
| A finalizer | Nothing tells when it runs. |
| A conversion operator | It changes a type with no sign in the code. |
| An anonymous type | A row has a name. |
| The attributes `SuppressMessage`, `UnconditionalSuppressMessage` and `GeneratedCode` | They turn a rule off in 1 place. Repair the code. |
| `#if`, `#region`, `#pragma` and each other directive | The code that the reader sees is the code that runs. |
| A statement outside a type | Each piece of code has an owner: D1. |

Check: `csharp_style`.

## The layout

### L1 - The form of a line

- A tab is 1 level.
- A space is inside each pair of parentheses with contents: `Step( rows )`.
- Each brace is alone on its line.
- The limit of a line is 120 columns. A tab counts as 4. An address alone on its line can be longer, since nothing can divide it.
- A file ends each line with LF.

Reason: with 1 form for all files, a difference in Git shows only work. LF is the form of all other files.
Check: `dotnet format`, with the settings of the toolchain, and `csharp_style` for the columns.

### L2 - The legal notice

`code.md`, *The legal notice*, gives its text and its form.
Check: `license`.

### L3 - The header of the file

`documentation_style.md`, *The header of a file*, tells what the header says. An empty line is above it and below it.

```text
/*
===============================================================================

	Climate is the weather of this moment.

===============================================================================
*/
```

- Each of its 2 lines of `=` has 79 characters. The text has a tab before each line, and at most 79 characters after it.
- The first word is the name of the file.
- A link is only in the part `Sources`. If a formula has no source, the part is 1 line with the reason: `Sources: none. Only geometry.`
- The header is the only comment of a file: AV2310.

Check: `file_headers`, `simplified_english` and `repeated_text`.

## C# 15

The code uses the newer spellings of C# 15. Each older spelling is a fault, and `csharp_analyzers` finds it.

| Rule | Older spelling | Newer spelling |
| --- | --- | --- |
| N1 | `ReferenceEquals( x, null )` or `(object)x == null` | `x is null` |
| N2 | `!( x is Player )` | `x is not Player` |
| N3 | `x as Player`, then a comparison with `null` | `x is Player player` |
| N4 | `DecayTable table = new DecayTable();` | `DecayTable table = new();` |
| N5 | `new List<int> { 1, 2 }` | `[1, 2]` |
| N6 | `items[items.Length - 1]` or `text.Substring( 1 )` | `items[^1]` or `text[1..]` |
| N7 | A `switch` whose cases only give a value | `x switch { ... }` |
| N8 | `namespace Name { ... }` | `namespace Name;` |
| N9 | `int count;`, then `out count` | `out int count` |
| N10 | `using ( ... ) { ... }` to the end of a block | `using Stream stream = ...;` |
| N11 | `x != null ? x : y` | `x ?? y`, `x ??= y` and `x?.Name` |
| N12 | A property that only gives a field of its own | `public int Points { get; private set; }` |

## The rules AV

This table has each rule of the published guide. The text of a rule is at `https://csharpcodingguidelines.com`, under its number.
The decision `Kept` tells that a tool checks the rule. The decision `Kept, person` tells that a person checks it.
The decisions `Changed` and `Rejected` give the reason.

| Rule | Decision | Check or reason |
| --- | --- | --- |
| AV0100 | Kept, person | A part of the program has one folder, and the others use only its functions. |
| AV0105 | Changed | The patterns here are the forms of rule D1. |
| AV0110 | Kept | D1 refuses a class of the project as a base. |
| AV0112 | Kept, person | A name and its effect agree. |
| AV0115 | Kept, person | The simple form wins, unless a measure shows the need of another. |
| AV0120 | Kept, person | No code exists for a need that is not there. |
| AV0125 | Kept, person | One fact has one place. Two equal lines with 2 reasons stay apart. |
| AV0130 | Rejected | Rows are data and functions are apart, so the 4 pillars do not apply. D1 to D18 replace them. |
| AV0135 | Kept, person | Each line gets the same check, whoever wrote it. |
| AV1000 | Kept | AV1000 finds a name with "And". D1 gives each type 1 purpose. |
| AV1001 | Changed | A row has no constructor. An object is ready after its constructor. |
| AV1002 | Kept | AV1561 limits the parameters to 3. |
| AV1003 | Rejected | The project declares no interface: S1. |
| AV1004 | Rejected | The project declares no interface: S1. |
| AV1005 | Rejected | Functions on rows need no interface to be apart: S1. |
| AV1008 | Rejected | Functions on rows have no state, and a static class holds them: D8. |
| AV1010 | Kept | The analyzer reports `new` on a member that hides one. |
| AV1011 | Rejected | No class of the project is a base: D16. |
| AV1013 | Rejected | No class of the project is a base: D16. |
| AV1014 | Kept, person | A function gets the row that it needs, and not the owner of the row. |
| AV1020 | Kept, person | Rules never change a table that they did not get, and a table never calls rules. |
| AV1025 | Rejected | State is in rows and tables, and behavior is in rules: D1. |
| AV1026 | Changed | The table keeps its count and its versions correct. A row has no rule of its own: D2. |
| AV1030 | Changed | A value is a `readonly record struct`, and a class is a table or an object: D1. |
| AV1032 | Rejected | The code calls the function by its name. S1 refuses a delegate type. |
| AV1035 | Kept, person | A project whose compiler refuses it says so. |
| AV1100 | Kept, person | The properties of an object can be set in any order. |
| AV1105 | Kept, person | A property costs no more than a field. Other work is a function. |
| AV1110 | Kept, person | Two states that exclude each other are 2 tables: D11. |
| AV1115 | Kept | AV1115 finds a name with "And". A person checks the rest. |
| AV1125 | Changed | D8 refuses a static value that can change. The code reads a static clock 1 time, and gives the value to the rules. |
| AV1130 | Changed | A table gives its rows as a `Span`, which costs no memory: D5. |
| AV1135 | Kept | The nullable types of the compiler and AV1135 check it. |
| AV1137 | Kept, person | A function takes the narrowest data that it needs. |
| AV1140 | Changed | An index of a row is a type of its own: D6. A simple number stays a number. |
| AV1145 | Changed | A function of the project is in its rules, and is called by the name of the class. |
| AV1150 | Kept | S1 refuses a local function. |
| AV1155 | Kept | IDE0032 asks for a property with no field of its own. |
| AV1200 | Changed | An error of the code stops with an assertion: D18. A result that can fail is a `Try` function. |
| AV1202 | Kept, person | A message tells the value and the limit. |
| AV1205 | Kept | CA2201 refuses the general exceptions. |
| AV1210 | Kept | AV1210 and CA1031 refuse a general `catch`. |
| AV1215 | Kept | CS4014 finds a task that no code awaits. |
| AV1225 | Rejected | S1 refuses events: D15. |
| AV1235 | Rejected | S1 refuses events: D15. |
| AV1240 | Kept, person | A generic type states its constraints. |
| AV1250 | Kept | AV1250 checks it. |
| AV1251 | Kept, person | Write `this` and `base` only where the code does not compile without them. |
| AV1500 | Kept | AV1500 checks the limit of 15. |
| AV1501 | Changed | A member is private if no other type uses it. The types are public, since a test program is a different assembly. |
| AV1502 | Kept | AV1502 checks it. |
| AV1505 | Kept, person | A library has a namespace with its name. A program can have none. |
| AV1506 | Kept | AV1506 checks the form of the name. |
| AV1507 | Kept | AV1507 checks it. |
| AV1508 | Rejected | A type is in 1 file, so it needs no name for its parts. |
| AV1515 | Kept, person | A number with a meaning is a constant with a name. |
| AV1520 | Changed | Never use `var`: IDE0008. The type is a fact that the reader needs. |
| AV1521 | Kept, person | A variable starts where its first value is known. |
| AV1522 | Kept | AV1522 checks it. |
| AV1523 | Kept | IDE0017 and IDE0028 check it. |
| AV1532 | Kept | AV1532 checks it. Two sets of rows become 2 functions. |
| AV1535 | Kept | IDE0011 and AV1535 check it. |
| AV1536 | Kept | AV1536, IDE0010 and IDE0072 check it. |
| AV1537 | Kept | AV1537 checks it. |
| AV1540 | Changed | A function returns early for each wrong input, and then has 1 way to its end. |
| AV1545 | Kept, person | Use a ternary for 2 short values. Never put a ternary in a ternary. |
| AV1546 | Changed | IDE0071 checks the form. |
| AV1547 | Kept, person | A condition with more than 2 parts gets a name. |
| AV1551 | Kept | AV1551 checks it. |
| AV1553 | Kept | AV1553 checks a default of `null`. |
| AV1554 | Kept | AV1554 checks it. |
| AV1555 | Kept | AV1555 checks it. |
| AV1561 | Kept | AV1561 checks the limit of 3. A larger set of values is a row. |
| AV1562 | Changed | `ref` is only for a row, and `out` is only for a `Try` function: D7. |
| AV1564 | Kept | AV1564 checks it. |
| AV1570 | Kept | N3 checks it. |
| AV1575 | Kept, person | Git keeps the old code. |
| AV1578 | Changed | A folder is a layer or a part: D19. |
| AV1582 | Kept, person | A text with more than 1 line is a raw text. |
| AV1585 | Changed | A row takes its values in 1 initializer. |
| AV1600 | Kept, person | The name of a test tells its rule: `tests.md`. |
| AV1602 | Rejected | A test is a table of rows, and not a class. |
| AV1605 | Kept, person | A case calls only public functions. |
| AV1608 | Kept, person | A row of a case shows only the values that matter. |
| AV1610 | Rejected | A row is made with 1 initializer, so no builder is necessary. |
| AV1615 | Kept, person | A case holds its values. |
| AV1618 | Kept, person | The expected values of a case are written in its table. |
| AV1620 | Kept, person | A group tests the code that its key `code` names. |
| AV1622 | Kept, person | A group of a table runs with its rules. |
| AV1701 | Kept, person | All names are in US English. |
| AV1702 | Kept | IDE1006 checks the case. `csharp_style` refuses a constant in upper case only. |
| AV1704 | Kept | AV1704 checks it. |
| AV1705 | Changed | A private field of an object starts with `_`. A constant and a `static readonly` field are in PascalCase. |
| AV1706 | Kept | AV1706 checks it. |
| AV1707 | Kept, person | A name tells the meaning, and not the type. |
| AV1708 | Kept | AV1708 checks the words that say nothing. |
| AV1709 | Kept, person | A type parameter starts with `T`: IDE1006. |
| AV1710 | Kept | AV1710 checks it. |
| AV1711 | Kept | AV1711 checks it. |
| AV1712 | Kept | AV1712 checks it. |
| AV1715 | Kept | AV1715 asks for a verb such as `Is` on a public `bool`. |
| AV1720 | Kept, person | A function starts with a verb. |
| AV1725 | Kept, person | As for AV1505. |
| AV1735 | Rejected | S1 refuses events: D15. |
| AV1739 | Kept | AV1739 checks it. |
| AV1745 | Kept | AV1745 checks it. |
| AV1755 | Kept, person | A person checks it, because the analyzer still has the older rule. |
| AV1800 | Changed | A table has its count, so the code reads the count. |
| AV1820 | Kept, person | Only a load and a request use `await`. |
| AV1825 | Changed | D14 gives the way. |
| AV1830 | Kept, person | A person looks for `Wait` and `Result`. The header tells which tasks can wait. |
| AV1835 | Changed | The data has 1 thread. After an `await`, code that changes it is on that thread again. |
| AV1840 | Kept | AV1840 checks it. |
| AV2202 | Kept | AV2202 and the rules N check it. |
| AV2210 | Kept | Each warning stops the build and the check. |
| AV2220 | Kept | S1 refuses the query syntax. |
| AV2225 | Kept | IDE0042 checks it. |
| AV2230 | Kept | AV2230 checks it. |
| AV2301 | Kept, person | All text is in US English. |
| AV2305 | Changed | The header describes the file, and only the names that need it: L3. |
| AV2306 | Kept, person | The header of the file is for the other developers. |
| AV2308 | Kept, person | The header tells the purpose. |
| AV2310 | Changed | No comment is in the code. `csharp_style` finds each one. |
| AV2316 | Changed | A reason that the code cannot show is a row of the header: L3. |
| AV2318 | Kept | AV2318 checks it. |
| AV2400 | Changed | L1 gives the layout. A line has at most 120 columns. |
| AV2402 | Kept | IDE0065 and `dotnet format` check the place and the order. |
| AV2406 | Kept, person | The order is: constants, fields, properties, constructor, public functions, private functions. |
| AV2407 | Kept | AV2407 and S1 check it. |
| AV2410 | Changed | A property that only reads has `=>`. A function has a block. |

## The other analyzers

`csharp_analyzers` also reports each rule `CA` of the .NET SDK, and the rules `IDE` that the settings of the toolchain name.
The settings of the toolchain also name each rule that is off, with its reason. No rule is off in any other place, and no project adds one.

## Attribution

The rules `AV` are cited by their numbers from the C# Coding Guidelines, copyright Dennis Doomen and Aviva Solutions, under CC BY-SA 4.0: https://github.com/dennisdoomen/CSharpGuidelines.
The words of this page are its own.
