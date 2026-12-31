# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""first_files has the first shader of a new project, and its cases.

PROOF, LINE
      The package holds the shader with its entry point. That needs no driver.
CASE  1 table runs the shader. The other case claims the entry point and the
      places of the resources, which the program that loads the file needs.
"""
SOURCE = 'src/main.slang'
RUN = ('{slang_run}', 'compute', '{out}/{name}.spv', 'double_values', '1x1x1')
PROOF = ('{python}', '{toolchain}/building/slang/shader_interface.py', '{out}/{name}.spv')
LINE = 'entry double_values GLCompute 8 1 1'
CASE = '''code = ["{source}"]

[[case]]
name = "double_values"
run = [{run}]
kind = "whole"
catches = "a value of the group that the shader leaves out"
claims = {{ status = 0 }}
rows = [
    {{ name = "each value of a group is doubled", in = "values 1 2 3 4 5 6 7 8", \
claims = {{ line = ["values 2 4 6 8 10 12 14 16"] }}, false = {{ in = "values 1 2 3 4 5 6 7 9", breaks = "line" }} }},
]

[[case]]
name = "the shader gives its entry point and its buffer to the program that loads it"
run = ["{{python}}", "{{toolchain}}/building/slang/shader_interface.py", "{{out}}/{name}.spv"]
process = "status"
kind = "wire"
claims = {{ status = 0, line = ["entry double_values GLCompute 8 1 1", "set 0 binding 0 values"] }}
false = {{ run = ["{{python}}", "-c", "print('entry main GLCompute 8 1 1'); print('set 0 binding 0 values')"], \
breaks = "entry double_values GLCompute 8 1 1" }}
'''
TEXT = '''/*
** SPDX-FileCopyrightText: {year} {holder}
**
** SPDX-License-Identifier: {license}
*/

/*
{bar}

main doubles each value of a buffer.

{bar}
*/

module main;

[[vk::binding(0, 0)]]
RWStructuredBuffer<float> values;

[shader("compute")]
[numthreads(8, 1, 1)]
void double_values(uint3 id: SV_DispatchThreadID)
{{
    values[id.x] *= 2.0;
}}
'''
