# Coding style of C++

C++ obeys this page, `coding_style.md` and `code.md`.

`cxx_style` checks the text of each file, and `cxx_constructs` checks its syntax tree.
For the other parts, see *The parts that a person checks*.

The goal of the style is code that shows each step that it does.
The code has no hidden control flow and no hidden allocation of memory.
Many problems of C++ code come from steps that the code does not show.
Thus this guide removes each feature of C++ that hides a step.

The features that the code can use are in *The features of C++23*.
Each example of code is a part of a file. It can use names that the rest of the file declares or uses.

### The rules of C that hold here

These rules of `coding_style_c.md` hold for C++ too. Their text is there, and this table gives the form of C++.

| Rule of C | The form in C++ |
| --- | --- |
| F7, the results | The same. But a result with `[[nodiscard]]` is never dropped, A8. |
| F8, the assertions, and F9, the states that cannot occur | The same. |
| V4, the levels of the pointers | The same. The tables of V4 of this page are its constant tables. |
| V5, the values of an enumeration | The same, for `enum class`. |
| C4, recursion, and C5, the bounds of the loops | The same. |
| A4, the extensions, and A5, the instructions of a processor | A9 and A10 of this page. |
| A6, the allocation of the memory | A7 of this page. |
| H1, a source declares no type | The same. *The code of others* states the only other case. |
| H5, the operators of the preprocessor, and H6, the place of the includes | The same. |

## G - The global scope

### G4 - The global variables

The first value of each global variable is a constant expression. Thus no code runs before `main` or after `main`.
This also applies to a `static` variable in a function and to a `thread_local` variable.
Mark each of these variables `constexpr`, or `constinit` if its value can change. Then the compiler proves that the first value is constant.

```cpp
constexpr double GOLDEN_RATIO = 1.61803398875;

[[nodiscard]] static uint32_t count_frame(void)
{
    static constinit uint32_t frames = 0;

    frames++;
    return (frames);
}
```

### G5 - static

A named namespace is allowed. Write its qualifier at each use of its names, also inside the namespace, for example `storage::is_alive(r)`.
Thus no call reaches a function through the namespace of an argument.

Do not write `using`, and do not declare a namespace with no name. Use `static` in its place.
A shared header has no namespace, H5. It keeps the prefix of the owner, F2.

```cpp
[[nodiscard]] static bool is_even(uint32_t value)
{
    return (value % 2 == 0);
}

namespace storage {

[[nodiscard]] bool is_alive(const storage_t *storage, uint64_t id);

}
```

A call writes the qualifier:

```cpp
if (!storage::is_alive(&world, id))
    return (false);
```

## F - The functions

### F2 - The names of the functions

These points are only for C++:

- A function of a type takes the type as its first parameter. A function of a table of V4 takes the context first.
- This parameter is a pointer if the type is a structure. A1 tells when the pointer is `const`.
- The name of a function of a type starts with the name of its owner: the name of the type without `_t`. Or the function is in a namespace with that name, G5.
- No two functions have the same name. Do not overload a function.

```cpp
[[nodiscard]] bool storage_is_alive(const storage_t *storage, uint64_t id);
[[nodiscard]] set_t *storage_get_set(storage_t *storage, uint32_t slot);
[[nodiscard]] float vec3_get_dot(vec3_t a, vec3_t b);
[[nodiscard]] float vec4_get_dot(vec4_t a, vec4_t b);
```

### F5 - The arguments

These points are only for C++:

- A parameter has no default value. Each call writes each argument.
- A parameter is not a reference, V3.
- A vector or a matrix is a value and not a structure. Give it as a copy, A5.
- A variadic function uses the `...` of C and `<stdarg.h>`. A parameter pack is refused, see *The refused features that hide a cost*.

```cpp
void storage_clear(storage_t *storage);
[[nodiscard]] size_t get_text_length(const char *text);
```

## L - The layout in a function

### L3 - The spaces

These points are only for C++:

- Put a space after `template` and after `requires`.
- Put the clause `requires` on the line after `template`, one level deeper.
- Do not put a space before `<` of template arguments, after `<` or before `>`.
- Write a cast as you write `sizeof`, for example `static_cast<float>(count)`.
- Do not put a space before `::` or after `::`.
- The `:` of a loop over an array has a space on each side.

```cpp
ratio = static_cast<float>(done) / static_cast<float>(total);
pushed = list_push<enemy_t>(&enemies, &enemy);
arch = arch_t::ARM;
```

## V - The variables and the types

### V1 - The names of the identifiers

These points are only for C++:

- The name of each type ends with `_t`: a structure, an `enum class` and a `typedef`.
- A type has one name. Give the name with `_t` to the structure itself, and add no `typedef`.
- An enumeration is an `enum class` with a name and a width.
- Write the name of the `enum class` and `::` before an item, for example `arch_t::ARM`.
- The name of a concept is in snake case, and does not end with `_t`.
- A shared header uses the forms of C for a structure and for an enumeration, H5.

```cpp
enum class arch_t : uint32_t {
    I386 = 0,
    X86_64,
    ARM,
};

struct pixel_t {
    int32_t x;
    int32_t y;
};
```

### V2 - The structures

These points are only for C++:

- A structure holds fields only. It has no member function, no constructor and no destructor. A5 refuses each `operator`.
- Each structure is trivially copyable and has a trivial destructor. The compiler then copies its bytes, and a copy or the end of a scope calls no function.
- A field has no default value. Give the values when you make the variable, for example with `= {}`.
- Initialize a structure with designators, for example `= {.x = 1, .y = 2}`, or with `= {}`. An array can take its values by position.
- Write `struct`. Do not write `class`, `public`, `private` or `protected`.
- A structure has no base and no `virtual` function. Use an interface, V4.

A class with a constructor and a method becomes a structure and its functions:

```cpp
struct counter_t {
    uint32_t value;
    uint32_t step;
};

[[nodiscard]] counter_t counter_create(uint32_t step)
{
    counter_t counter = {.value = 0, .step = step};

    return (counter);
}

void counter_add(counter_t *counter)
{
    counter->value += counter->step;
}
```

### V3 - The pointers

Do not declare a reference, with `&` or with `&&`. Use a pointer. A1 tells when the pointer is `const`.

### V4 - The interfaces

An interface lets one call reach a different function for each kind of value.
A value of an interface holds a pointer to a table of functions and a pointer to its context.
The table is a structure of pointers to functions. Each kind of value has one `constexpr` table, and its values share it.

The first parameter of each function of the table is the context. The function converts it with `static_cast`, A6.
A pointer of the table can be `nullptr`. Before a call through the table, examine the pointer.

```cpp
struct reader_ops_t {
    size_t (*read)(void *context, uint8_t *data, size_t size);
    void (*close)(void *context);
};

struct reader_t {
    const reader_ops_t *ops;
    void *context;
};

[[nodiscard]] static size_t file_read_bytes(void *context, uint8_t *data,
    size_t size)
{
    const file_t *file = static_cast<const file_t *>(context);

    return (fread(data, 1, size, file->stream));
}

constexpr reader_ops_t FILE_READER_OPS = {
    .read = file_read_bytes,
    .close = nullptr,
};

[[nodiscard]] size_t reader_read(const reader_t *reader, uint8_t *data,
    size_t size)
{
    if (reader->ops->read == nullptr)
        return (0);
    return (reader->ops->read(reader->context, data, size));
}
```

A value of the kind file points to the table of that kind:

```cpp
reader_t reader = {.ops = &FILE_READER_OPS, .context = &file};
```

## C - The control structures

Each control structure of C is allowed, if no rule refuses it.
A control structure that only C++ has is refused, except the loop of C4 and `if constexpr` of A4.

### C4 - The loops over an array

A loop `for (item : array)` is allowed only over an array of C. This loop calls no function.
Over a different set of items, use an index.

```cpp
constexpr float WEIGHTS[] = {0.5f, 0.25f, 0.25f};

[[nodiscard]] static float get_total_weight(void)
{
    float total = 0.0f;

    for (float weight : WEIGHTS)
        total += weight;
    return (total);
}
```

## A - The advanced rules

### A2 - The types

Do not write `auto`. Write the type of each variable, of each parameter and of each result.

This code breaks the rule:

```cpp
auto size = get_obj_size(object);
```

### A4 - The templates

A template is allowed only for a generic type, for the functions of that type, and for the concepts of their parameters.

- A parameter of a template is a type, or a value of an integer type or of an `enum class`.
- Each type parameter has a concept, with the clause `requires`. A value parameter is never a pointer or a float.
- A concept is also a template. Its own parameter has no concept.
- Do not write an explicit or a partial specialization.
- Each use writes its template arguments, the types and the values. The compiler does not deduce them.
- A variable template follows the same rules, for example `ZERO<float>`.
- `if constexpr` is allowed only in a template, and only with a condition that reads a parameter of the template.

```cpp
template <typename item_t>
concept list_item = requires (item_t a, item_t b) {
    a = b;
};

template <typename item_t>
    requires list_item<item_t>
struct list_t {
    item_t *items;
    size_t count;
    size_t capacity;
};

template <typename item_t>
    requires list_item<item_t>
[[nodiscard]] bool list_push(list_t<item_t> *list, const item_t *item)
{
    if (list->count == list->capacity)
        return (false);
    list->items[list->count] = *item;
    list->count++;
    return (true);
}

template <typename item_t>
    requires list_item<item_t>
constexpr item_t ZERO = static_cast<item_t>(0);
```

A call writes the type of the item:

```cpp
if (!list_push<enemy_t>(&enemies, &enemy))
    return (false);
```

### A5 - The operators and the math types

Do not declare an `operator`, also not a conversion operator. Use the operators that the language gives.

A math type is a vector type or a matrix type of clang.
The operators of a vector type work on each element and call no function.
The operators of a matrix type also work on each element, except the `*` of two matrices.
A product that does not work on each element is a named function, for example `vec3_get_dot` or `vec3_get_cross`.
The `*` of two matrices is such a product. Only its named function uses it, for example `mat4_get_product`.

A vector and a matrix are values. Give them to a function as a copy.
The matrix types need `-fenable-matrix`, see *The flags*.

```cpp
typedef float [[clang::ext_vector_type(3)]] vec3_t;
typedef float [[clang::matrix_type(4, 4)]] mat4_t;

[[nodiscard]] float vec3_get_dot(vec3_t a, vec3_t b)
{
    vec3_t product = a * b;

    return (product.x + product.y + product.z);
}

[[nodiscard]] mat4_t mat4_get_product(mat4_t a, mat4_t b)
{
    return (a * b);
}
```

An operator on vectors works on each element:

```cpp
position = velocity * 2.0f + start;
```

### A6 - The conversions

Write each conversion that can lose a value or change a sign. Use `static_cast`.
Do not use a cast of C, a functional cast such as `float(x)`, or `const_cast`. They do not show which conversion they do.
No conversion calls a function, because a structure has no constructor, V2, and no conversion operator, A5.

Read only the member of a union that was written last.
Use `reinterpret_cast` only to a pointer to `unsigned char`, `uint8_t` or `char`, to read the bytes of a value.
An intrinsic that loads or stores a vector of the processor can also take a pointer of its vector type, A10.
To read the bytes of a value as a different type, copy them with `memcpy`.

```cpp
uint8_t low = static_cast<uint8_t>(value & 0xffu);
const uint8_t *bytes = reinterpret_cast<const uint8_t *>(&header);
memcpy(&bits, &ratio, sizeof(bits));
```

### A7 - The allocations

A function that takes memory takes an allocator as a parameter. Thus each allocation shows in the call.
The section on the data of `code.md` tells which functions can take memory.
Do not use `new` or `delete`. An allocator is an interface, V4.

These functions of the C library allocate or release memory: `malloc`, `calloc`, `realloc`, `aligned_alloc` and `free`.
Where the C library has them, `free_sized`, `free_aligned_sized`, `strdup` and `strndup` do too.
Only the functions of an allocator call them.
The allocator gives `void *`. Convert it to the type of the data with `static_cast`.

A value that holds memory has a function that releases it. The caller calls this function, because no destructor does.

```cpp
struct allocator_ops_t {
    void *(*allocate)(void *context, size_t size, size_t alignment);
    void (*release)(void *context, void *memory, size_t size);
};

struct allocator_t {
    const allocator_ops_t *ops;
    void *context;
};

[[nodiscard]] bool buf_create(buf_t *buf, const allocator_t *alloc, size_t size)
{
    void *memory = nullptr;

    if (alloc->ops->allocate == nullptr)
        return (false);
    memory = alloc->ops->allocate(alloc->context, size, alignof(uint8_t));
    if (memory == nullptr)
        return (false);
    buf->data = static_cast<uint8_t *>(memory);
    buf->size = size;
    return (true);
}

void buf_destroy(buf_t *buf, const allocator_t *alloc);
```

A function that makes 2 values releases the first value when the second one fails:

```cpp
[[nodiscard]] bool pair_create(pair_t *pair, const allocator_t *alloc,
    size_t size)
{
    if (!buf_create(&pair->first, alloc, size))
        return (false);
    if (!buf_create(&pair->second, alloc, size)) {
        buf_destroy(&pair->first, alloc);
        return (false);
    }
    return (true);
}
```

### A8 - The errors

A function that can fail returns its error as a value: a `bool` or an `enum class` of errors.
`[[nodiscard]]` marks each function that returns a value. The caller examines the result.
Do not cast the result to `void`, also not with `static_cast<void>`.

```cpp
enum class read_error_t : uint32_t {
    NONE = 0,
    END,
    DEVICE,
};

[[nodiscard]] read_error_t file_read(file_t *file, uint8_t *data, size_t size);
```

The function gives each failure as an item of the enumeration:

```cpp
read_error_t file_read(file_t *file, uint8_t *data, size_t size)
{
    size_t count = fread(data, 1, size, file->stream);

    if (count == size)
        return (read_error_t::NONE);
    if (feof(file->stream) != 0)
        return (read_error_t::END);
    return (read_error_t::DEVICE);
}
```

### A9 - The extensions of the compiler

The rule A4 of `coding_style_c.md` holds for C++ too, with the same list and the same form.

### A10 - The instructions of a processor

The rule A5 of `coding_style_c.md` holds for C++ too, with the same list and the same form.

## H - The headers

### H1 - The contents of a header

A file `.hpp` can also hold these items:

- the templates of the generic types and of their functions, A4,
- the concepts of the parameters of these templates, A4,
- functions `static constexpr` and `static consteval`.

```cpp
[[nodiscard]] static constexpr uint32_t get_mask(uint32_t bits)
{
    return ((1u << bits) - 1u);
}
```

### H5 - The shared headers

A shared header is a file `.h` of `include` that C and C++ both read. A header for C++ only is a file `.hpp`.
A shared header holds only what C23 and C++23 both accept:

- the structures in the form of C, `typedef struct { ... } name_t;`,
- the enumerations of C23 with a width, for example `enum kind : uint32_t {`,
- the constants `constexpr`,
- the declarations of functions.

In a shared header, these forms replace the forms of V1. Out of a shared header, they are refused.
Write `enum kind` as the type of an enumeration, because C needs the keyword.
Put `extern "C"` around the declarations of the functions, behind `#ifdef __cplusplus`. The block of `extern "C"` adds no level, L2.
A shared header is also a header of C, so the style of the C code of the project also applies to it.

```c
#ifndef READER_H
    #define READER_H

    #include <stddef.h>
    #include <stdint.h>

constexpr uint32_t READER_VERSION = 1;

enum reader_kind : uint32_t {
    READER_FILE = 1,
    READER_MEMORY = 2,
};

typedef struct {
    enum reader_kind kind;
    size_t size;
} reader_info_t;

    #ifdef __cplusplus
extern "C" {
    #endif

[[nodiscard]] bool reader_get_info(const char *path, reader_info_t *info);

    #ifdef __cplusplus
}
    #endif
#endif
```

## The code of others

A C++ library of others obeys its own rules. This section tells how a source uses one. It holds for each project.

A name is of others if no file of the project declares it. This holds for a class, a function and a macro. No setting and no list names a library.

### The use of a library

- A source that includes a header of others can use what that header declares, in the form that it demands. Examples are an object with a constructor, a call of a member function and an argument that is a reference.
- What the source declares itself obeys all rules.
- Only a header of C gives its functions to the rest of the project. No header of the project includes a C++ library of others, also not through another header.
- The build gives the C++ library of the compiler to such a source, with no setting. The source includes no header of it, except `<new>`.

### A type with a base of others

`code.md`, *A base of others*, tells when such a type is allowed. In C++ it has this form:

| Part | The form |
| --- | --- |
| The place | A source. If the library marks the type, the type stands in a header that only the sources with this library include. |
| The head | `struct name_t final : library::base`. Each of its bases is of others. |
| A function | It has the signature of the base, and `override`. It holds 1 call of a function of ours, and `return` if it gives a value. |
| An argument of that call | A value. It holds no `?:`, `&&`, `||`, `=`, `++` or `--`. |
| The call of the base | The same function of the base, before our call, after it, or as its argument. Only if the library demands it. |
| The fields | 1 pointer to our context, with no value. |
| The constructor | Only if the base has none without arguments. It gives the base its arguments, sets no field, and has the body `{}`. |
| The start and the end | 1 function of ours makes the object and sets the field. 1 function ends it. |

In the braces and in the head of such a type, 3 rules do not hold. Each other rule holds:

- V2, for the words `final`, `override` and `explicit`,
- V3, for the references of a signature,
- H1, for the place.

A mark is a macro of the library that stands directly at a type or at a function. The library then reads the text itself, so it decides more of the form:

- At a type, the mark permits the name, `class`, `public:` and a head with no `final`.
- At a function, the mark takes the place of `override`. The function still holds only its 1 call.

`new` is allowed only for such a type, and only in memory that exists: `new (memory) name_t(...)`. The function that ends the object then calls its destructor.
A local variable needs neither of them.

In this example, the library `glass` demands a type that gets the events of a screen. The header `window.h` is a header of C, and declares `window_run`:

```cpp
#include <glass.hpp>
#include <new>
#include <window.h>

struct window_events_t final : glass::events {
    window_t *window;

    explicit window_events_t(glass::screen &screen) : glass::events(screen) {}
    void resize(const glass::size &size) override
    {
        window_set_size(window, size.width, size.height);
    }
    bool key(int key) override
    {
        glass::events::key(key);
        return (window_press_key(window, key));
    }
};

[[nodiscard]] static window_events_t *events_open(void *memory,
    glass::screen *screen, window_t *window)
{
    window_events_t *events = new (memory) window_events_t(*screen);

    events->window = window;
    return (events);
}

static void events_close(window_events_t *events)
{
    events->~window_events_t();
}

void window_run(window_t *window)
{
    alignas(window_events_t) uint8_t memory[sizeof(window_events_t)] = {};
    glass::screen screen = {};
    window_events_t *events = events_open(memory, &screen, window);

    glass::run(*events);
    events_close(events);
}
```

This code breaks the rule. The function decides, so no test of ours can call its code with no library:

```cpp
void resize(const glass::size &size) override
{
    if (size.width > 0)
        window_set_size(window, size.width, size.height);
}
```

## The data

The rules on data are the same in each language: `code.md`. This table gives their forms in C++:

| Rule | The form |
| --- | --- |
| The things of 1 kind are rows of 1 table | `row_t *rows; uint32_t count;`, or the generic table of A4. Not `row_t **rows`, and not `row_t *next`. |
| A row owns no memory | `uint32_t name_at; uint32_t name_length;`. Not `char *name` that a function releases. |
| A reference that is kept is an identifier | `struct row_id_t { uint32_t place; uint32_t version; };` |
| A loop never asks if a place is in use | `for (uint32_t i = 0; i < table->used_count; i++)` with `table->rows[table->used[i]]`. |
| A row has at most 1 flag | `enum class file_state_t : uint32_t` |
| 1 call for all rows | A function of a table of V4 takes `const row_t *rows, uint32_t count`. |
| Memory has an owner, and no loop takes it | The allocator of A7, before the loop. |
| A row has at most 64 bytes | `sizeof(row_t)` on each target. A generic row counts with each of its types. |

## The spellings

The older spellings N1 to N13 of `coding_style_c.md` are faults in C++ too, without the 2 rows of `enum`. These rows are only for C++:

| Fault | Spelling |
| --- | --- |
| `NULL` or `0` as a pointer | `nullptr` |
| `#include <cstdio>`, a header of the C++ library | `#include <stdio.h>` |
| `enum kind : uint32_t {`, an `enum` with no `class` | `enum class kind_t : uint32_t {` |
| `enum class kind_t {`, an `enum class` with no width | The `enum class` with its width |
| `typedef struct point {`, a second name for a structure | `struct point_t {` |
| `struct point_t p;`, a keyword before the name of a type | `point_t p;` |

## The features of C++23

This guide is an allow list. The code uses only the features that *The allowed features* allows.
Each other feature is refused, also a feature that this guide does not name.
A feature of a standard after C++23 is refused until this guide allows it by name.

Only a change of this guide can allow a feature that this section refuses.

The refused features are in groups, by what they hide. Each row gives the reason, and what to write in its place.

### The allowed features

| Feature | What it hides | Rule |
| --- | --- | --- |
| The features of C23 that C++23 also has | Only what they hide in C | Allowed, if no rule of this guide refuses it. |
| `static_assert`, `alignas`, `alignof` and the digit separator `'` | Nothing | Allowed. |
| `[[maybe_unused]]`, `[[fallthrough]]` and `[[noreturn]]` | Nothing | Allowed. |
| `[[nodiscard]]` | Nothing. It adds a check. | Allowed, on each function that returns a value, F7 of the C page. |
| `[[likely]]` and `[[unlikely]]` | Nothing. They only guide the compiler. | Allowed. |
| The suffixes `z` and `uz` of an integer | Nothing. They give the signed type of `size_t`, and `size_t`. | Allowed. |
| The headers of the C library | Only what they hide in C | Allowed only in the list of *The allowed headers of the C library*. |
| `constexpr` variables and `constinit` | Nothing. They add a check. | Allowed, G4. |
| `constexpr` and `consteval` functions | A `constexpr` function can run at run time, as a call that the code shows. | Allowed, H1. |
| Designated initializers, also nested, `.in.a = 1` | Nothing | Allowed, with the fields in their order. Nested designators need the flag `-Wno-c99-designator` of *The flags*. |
| `#embed` | Nothing. It gives the bytes of a file where it is written. | Allowed. It needs the flag `-Wno-c23-extensions` of *The flags*. The check refuses each other extension of C23 that this flag lets through. |
| `_BitInt(N)` | Nothing | Allowed. It needs the flag `-Wno-bit-int-extension` of *The flags*. |
| `enum class` | Nothing. It removes a conversion. | Allowed, with a width, V1. |
| The operator `::` | Nothing | Allowed after the name of an `enum class`, V1, and after the name of a namespace, G5. |
| A named namespace | Nothing, when each use writes its qualifier | Allowed, G5. |
| The name of a structure as a type, with no `struct` | Nothing | Allowed, V1. |
| `nullptr` | Nothing | Allowed. |
| `extern "C"` | Nothing. It shows the linkage of C. | Allowed only in a shared header, H5. |
| The loop over an array of C | Nothing | Allowed, C4. |
| The extensions of the compiler | Only what each one hides | Allowed only in the list of A9. |
| The intrinsics of a family of processors | Nothing. Each one names its instruction. | Allowed behind `#if`, with a portable `#else`, A10. |
| `if constexpr` | A branch that the compiler removes | Allowed only in a template, A4. |
| Templates and concepts | Code for each type | Allowed with the conditions of A4. |
| Value parameters of a template and variable templates | Nothing more than a template: the call writes them | Allowed with the conditions of A4. |
| The vector and matrix types of clang | Nothing. Their operators are built in. | Allowed, A5. |
| The swizzles of a vector, for example `v.xy` | Nothing. They name the elements. | Allowed, A5. |
| Raw string literals, `R"(...)"` | Nothing | Allowed. |
| Named and delimited escapes, `\N{...}` and `\x{...}` | Nothing | Allowed. |
| The macros that test a feature, `__cpp_*` and `__has_cpp_attribute` | Nothing | Allowed. |
| `static_cast` | Nothing. It shows the conversion. | Allowed, A6. |
| `reinterpret_cast` | A break of the rules of aliasing, if the new type is not a type of bytes | Allowed only to a pointer to `unsigned char`, `uint8_t` or `char`, A6. |
| The implicit copy, move, constructor and destructor | Calls that the code does not show | Allowed only when trivial, V2. |

### The allowed headers of the C library

The code includes only these headers of the C library, and the headers of the intrinsics of A10. They build on each platform, also with `-nostdlib++`.

```text
<assert.h>    <ctype.h>     <errno.h>     <fenv.h>      <float.h>
<inttypes.h>  <limits.h>    <locale.h>    <math.h>      <signal.h>
<stdarg.h>    <stdatomic.h> <stddef.h>    <stdint.h>    <stdio.h>
<stdlib.h>    <string.h>    <time.h>      <wchar.h>     <wctype.h>
```

### The refused features that hide a type

| Feature | What it hides | Rule |
| --- | --- | --- |
| `auto` | The type of the variable | Refused. Write the type, A2. |
| `decltype` | The type of an expression | Refused. Write the type, A2. |
| Trailing return types, `auto f(void) -> int32_t` | The type of the result, at the start of the declaration | Refused. Write the type first, A2. |
| Class template argument deduction | The arguments of a template | Refused. Write the arguments, A4. |
| Aliases with `using` | A second form of `typedef`, also for a template | Refused. Write `typedef`, V1. |
| `using enum` | The name of the enumeration of an item | Refused. Write `kind_t::ITEM`, V1. |
| A cast from one vector type to another | A copy of the bits, not a conversion of each element | Refused. Write `__builtin_convertvector`, A5. |
| `char8_t` and the prefix `u8` | A second type of text. The C library, the OS and the shared headers take `char`, so each use needs a cast, and the type differs between C and C++. | Refused. A text of the project is UTF-8 in `char`. Write `uint8_t` for bytes. |
| The casts of C, the functional casts and `const_cast` | Which conversion the cast does | Refused. Write `static_cast` or `reinterpret_cast`, A6. |
| Lossy implicit conversions | A loss of a value, or a change of the sign | Refused, A6. |
| References | A call `f(x)` that can change `x` | Refused, V3. |
| `mutable` | A change of a value that is `const` | Refused. Do not mark the value `const`, A1. |
| Structured bindings | Aliases, and calls to `get` | Refused. Declare one variable on a line, L5. |
| RTTI: `typeid` and `dynamic_cast` | A test of the type at run time, and tables of types | Refused. Keep the kind of a value in a field. |

### The refused features that hide a call

| Feature | What it hides | Rule |
| --- | --- | --- |
| Member functions | The pointer `this` | Refused, V2. |
| Constructors, also converting constructors and `explicit` | A call in `x_t x = 5;` | Refused, V2. |
| `= default` and `= delete` | They make or remove a special member function or an overload. V2 keeps each structure trivial, and F2 refuses overloads. | Refused. Write nothing, V2 and F2. |
| User destructors | A call at the end of a scope | Refused, V2. |
| Default values of fields | A constructor that the code does not show | Refused, V2. |
| A declaration of an `operator`, also a conversion operator | A call in `a + b` or in `int32_t i = x;` | Refused, A5. |
| User-defined literals, `operator ""` | A call in `12_km` | Refused, A5. |
| The three-way comparison `<=>` | A call of an operator, and the header `<compare>` of the C++ library | Refused. Compare with `<` and `==`, or call a named function. |
| Default arguments | A value that the call does not show | Refused, F5. |
| Default arguments of a template | An argument of a template that the use does not show | Refused. Each use writes its arguments, A4. |
| The short forms of a constraint, `template <list_item item_t>` and `list_item auto x` | A second form of `requires`, and `auto` | Refused. Write the clause `requires`, A4. |
| An explicit instantiation and `extern template` | A copy of a template that no use makes | Refused. A use that writes its arguments makes the copy, A4. |
| Pointers to members, `&point_t::x`, `.*` and `->*` | An offset or a call through a hidden table | Refused. Use `offsetof` of `<stddef.h>`, or an interface, V4. |
| A list initialization with no `=`, `point_t p{1, 2};` | It looks like a call, and it gives the values by position | Refused. Write `point_t p = {.x = 1, .y = 2};`, V2. |
| Function overloading | The types of the arguments select the function | Refused, F2. |
| Parenthesized aggregate initialization, `point_t p(1, 2);` | It looks like a call to a constructor | Refused. Write `point_t p = {.x = 1, .y = 2};`. |
| The directive `using`, a declaration `using`, and a namespace with no name | Names that come into a scope with no qualifier | Refused, G5. |
| A call with no qualifier to a name of a namespace | The lookup that the arguments select | Refused. Write the qualifier, G5. |
| Lambdas | With captures, copies of variables. With no capture, a type with no name, and an implicit conversion to a pointer to a function. | Refused. Write a named `static` function, G5 and F2. |
| `virtual`, inheritance, `final` and `override` | A call through a hidden table, a hidden pointer in each value, and a change of the layout and of the pointer | Refused. Use an interface, V4, or put the other structure in a field. *The code of others* states the only other case. |
| `std::function` | A hidden type, an allocation and a call through a pointer | Refused. Use an interface, V4. |
| `std::expected`, `std::optional` and `std::span` | Calls of operators, and a stop on a bad access | Refused. Return the error, A8, and give the result through a pointer. |
| `<complex.h>` and `<tgmath.h>` | Overloads: the functions of `<tgmath.h>` are `overloadable`, and the type `_Complex` is not C++ | Refused. Use `<math.h>` and the math types, A5. |
| Static initialization that runs code | Code before `main`, in an order that is not known | Refused, G4. |
| `atexit` and `at_quick_exit` | Code after `main` | Refused. Before `main` returns, call the functions that release the values, A7. |

### The refused features that hide a jump

| Feature | What it hides | Rule |
| --- | --- | --- |
| `throw`, `try` and `catch` | A jump out of a call that the call does not show | Refused. Return the error as a value, A8. |
| `noexcept` | A stop of the program if a `throw` leaves the function | Refused. Write nothing, because no code throws. |
| `<setjmp.h>` | A jump out of a function that the call does not show | Refused. Return the error as a value, A8. |
| `[[reproducible]]` and `[[unsequenced]]` | Promises of C23 about the effects of a function. A false promise gives undefined behavior. | Refused. Write nothing. |
| `[[carries_dependency]]` | An order of memory of `memory_order_consume`, which compilers treat as `acquire` | Refused. Give the order with the `_explicit` functions, A3. |
| `[[assume]]` | Undefined behavior when its condition is false | Refused, as `__builtin_assume`, A9. |
| `if consteval` | A selection of the code by the context of the call | Refused. Write a `consteval` function and a different function for run time. |
| `if`, `switch` and the loop over an array, with an init statement | A declaration in the head of a control structure | Refused. Declare the variable at the start of the function, L5. |
| Coroutines | Hidden points of suspension, and a frame on the heap | Refused. Keep the state in a structure. |
| Declarations `asm` | Instructions that the compiler does not examine | Refused. Use an intrinsic, A10. |

### The refused features that hide a layout

| Feature | What it hides | Rule |
| --- | --- | --- |
| `class`, `public`, `private`, `protected` and `friend` | Rules of access. A structure with mixed access does not have the standard layout. | Refused. Write `struct`, V2. |
| `[[no_unique_address]]` | A field with no bytes, or a field that shares its bytes | Refused. Remove an empty field. |
| Static data members and nested types | A global variable or a type inside a structure, which holds fields only | Refused. Declare them at the file scope, V2 and G4. |
| Inline variables | One variable from a copy in each unit, which the linker merges | Refused. Declare the variable in a header, and define it in one source. |

### The refused features that hide a cost

| Feature | What it hides | Rule |
| --- | --- | --- |
| Parameter packs, fold expressions and variadic templates | Code that the compiler writes for each argument, which the source does not show | Refused. Use the `...` of C with `<stdarg.h>`, F5, or an array and its count. |
| Modules: `export module`, `import` and `export` | 2 more steps and an order of the sources in each build, which the source does not show | Refused. A header does the same. |
| Template template parameters | A template that is passed to a template: a second level of templates | Refused. Pass the types, A4. |
| `new` and `delete` | A call to the heap and to a constructor | Refused. Give an allocator, A7. *The code of others* permits `new` in memory that exists already. |
| The C++ standard library: containers, `string`, iostreams and ranges | Allocations, global state, and a stop of the program on a failure | Refused. Use a generic type of the project, A4, or the C library. |

### The refused features of C23 that C++23 does not have

C++23 does not have these features of C23. Clang accepts some of them only as an extension.

| Feature | What it hides | Rule |
| --- | --- | --- |
| Variable length arrays | An allocation on the stack with a size that is not known | Refused. Use a constant size, or an allocator, A7. |
| Flexible array members | A size of the structure that is not its size | Refused. Give the items through a pointer in a field. |
| `typeof` and `typeof_unqual` | The type of an expression, as `decltype` | Refused. Write the type, A2. |
| `_Decimal32`, `_Decimal64` and `_Decimal128` | Clang does not build them in C++ | Refused. Use an integer that counts the smallest unit. |
| `restrict` and `__restrict` | A promise that 2 pointers do not overlap. A false promise gives undefined behavior, as `[[assume]]`. | Refused. Write nothing. |
| `_Generic` | A selection of an expression by the type | Refused. Give each function its own name, F2. |
| Compound literals, `(point_t){1, 2}` | A value with a different lifetime in C++ | Refused. Declare a variable with its values. |
| Array and mixed designators | An index that C++ does not accept, also as an extension | Refused. Name each field, in their order. |
| The keyword `_Atomic` | Not in C++23 | Refused. Write a type of `<stdatomic.h>`, A3. |
| `<threads.h>` | Not in C++23, and not on each platform | Refused. Use the OS layer of the project, A3. |
| `<stdckdint.h>`, `<stdbit.h>` and `<uchar.h>` | `<stdbit.h>` is absent on Windows. `<stdckdint.h>` is not in C++23. `<uchar.h>` is absent on some systems. | Refused. Use the builtins of A9. `char16_t` and `char32_t` go with `<uchar.h>`. |

## The flags

Compile each file of C++ with these flags. They make the compiler refuse a part of the faults of this guide.
The column Test gives the version of zig that tested the effect of the flag on code that breaks it.

| Flag | Effect | Test |
| --- | --- | --- |
| `-std=c++23` | Selects the language C++23. | Tested with zig 0.17.1. |
| `-fno-exceptions` | Makes `try` and `throw` compile errors. | Tested with zig 0.17.1. |
| `-fno-rtti` | Makes `typeid` and `dynamic_cast` compile errors. A source that includes a C++ library of others gets no such flag. | Tested with zig 0.17.1. |
| `-nostdlib++` | Removes the headers of the C++ library. The headers of the C library still build. A source that includes a C++ library of others gets no such flag. | Tested with zig 0.17.1. |
| `-Wall` and `-Wextra` | Turn on the usual warnings. | Tested with zig 0.17.1. |
| `-Werror` | Makes each warning an error. | Tested with zig 0.17.1. |
| `-pedantic-errors` | Makes an error of each extension that the standard refuses. The types of A5 still build. | Tested with zig 0.17.1. |
| `-Wconversion` | Warns about an implicit conversion that can lose a value. | Tested with zig 0.17.1. |
| `-Wsign-conversion` | Warns about an implicit conversion that changes the sign. `-Wconversion` also turns it on; the flag states it. | Tested with zig 0.17.1. |
| `-Wold-style-cast` | Warns about a cast of C. It does not find a functional cast such as `float(x)`. | Tested with zig 0.17.1. |
| `-Wimplicit-fallthrough` | Warns about a `case` that continues into the next `case` with no `[[fallthrough]]`. | Tested with zig 0.17.1. |
| `-Wvla` | Warns about an array with a size that is not constant. C++ already warns about it; the flag states it. | Tested with zig 0.17.1. |
| `-Wreorder-init-list` | Warns about designated initializers that are not in the order of the fields. C++ already warns about it; the flag states it. | Tested with zig 0.17.1. |
| `-Wglobal-constructors` and `-Wexit-time-destructors` | Warn about code that runs before `main` or after `main`. | Tested with zig 0.17.1. |
| `-Wzero-as-null-pointer-constant` | Warns about `0` as a pointer. | Tested with zig 0.17.1. |
| `-fenable-matrix` | Enables the matrix types of A5. | Tested with zig 0.17.1. |
| `-Wno-c23-extensions` | Lets `#embed` build in C++. The check refuses each other extension of C23. | Tested with zig 0.17.1. |
| `-Wno-bit-int-extension` | Lets `_BitInt(N)` build in C++. | Tested with zig 0.17.1. |
| `-Wno-c99-designator` | Lets nested designators build in C++. `-Wextra` still demands each field. | Tested with zig 0.17.1. |

## The parts that a person checks

No program can decide these parts, so the review checks them.
The rows of `coding_style_c.md`, *The parts that a person checks*, for O1 to F9 and for V4, C2 and C5 hold here too.

| Rule | A program checks | A person checks | Reason |
| --- | --- | --- | --- |
| F2 | No 2 functions have the same name. | That the name starts with the name of its owner. | The owner is a choice of design. |
| V2 | The parts of a structure, and the names at its values. | A field of a type of others, which can have a destructor. | The project does not declare that type. |
| V4 | The type of the interface. | The test for `nullptr` before a call through a table. | The check does not follow the values. |
| A4 | The parameters, the concepts and the arguments. | That the type is generic. | It needs the use of the type. |
| A5 | That no `operator` is declared. | A `*` of 2 matrices out of its function. | No check of these types exists. |
| A6 | The form of each cast. The compiler finds a conversion that loses a value. | The member of a union that was written last. | No program can follow each value. |
| A7 | That only the functions of an allocator call `malloc` and the others. An allocator is a table with a function that gives an address for a size, and a function that takes it back. | That the parameter is an allocator, and that each value is released. The runs of `--leaks` help. | It needs the meaning of the code. |
| A8 | `[[nodiscard]]`, and no cast to `void`. | That the caller uses the result. | A test of the result can do nothing. |
| H5 | That a shared header has no body of a function. The compilers of both languages read it. | That the header needs both languages. | Only a person knows its users. |
| The code of others | The form of the type, and who calls it. | That the library demands the type, the constructor and the call of the base. | The page of the library tells it. |
| The data | The same as in C. Each instance of a template is a type and a function of its own. | The rows on A6 in `coding_style_c.md`, *The parts that a person checks*. | They need the meaning of the code. |

## Attribution

The rules of C++ come from these sources:

- The Zig overview, for the goal and for the allocators: https://ziglang.org/learn/overview/
- The Doom 3 Code Style Conventions, for the functions with no overloading: https://fabiensanglard.net/fd_proxy/doom3/CodeStyleConventions.pdf
- The JSF AV C++ Coding Standards, for the conversions, `throw` and the constraints of templates: https://www.stroustrup.com/JSF-AV-rules.pdf
- Array programming in Odin, for the math types with built-in operators: https://github.com/odin-lang/Odin/discussions/2731
- Orthodox C++, for a subset of C++ near to C: https://gist.github.com/bkaradzic/2e39896bc7d8c34e042b
- The C++ features of Chromium, for the coroutines and `std::function`: https://chromium.googlesource.com/chromium/src/+/main/styleguide/c++/c++-features.md
- The language pages of cppreference, for the features of each standard of C++: https://en.cppreference.com/w/cpp/23
