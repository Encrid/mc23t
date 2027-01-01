# SPDX-FileCopyrightText: 2026 Enkrid
#
# SPDX-License-Identifier: AGPL-3.0-only
"""started_shaders: the build refuses an entry of a stage that no tool of ours can
start, and names it. No case could run it, so no package could ship it.

OTHERS  For each stage that the tools cannot start, its name in Slang, its name in
        SPIR-V, and an entry. The rule draws 2 of them for each seed.
OURS    The 3 stages that they can start. Each seed has all of them in 1 file,
        and each drawn one stands beside them.
"""
from projects.claims import claim, need_refusal
from projects.put_files import put_text
from projects.small_projects import Project
from projects.toml_text import toml_text

REFUSED = 'the build refuses an entry of a stage that the tools cannot start, and names it'
MADE = 'the build makes a shader with an entry of each stage that the tools can start'
CLAIMS = REFUSED, MADE
FAULTS = {
    'each stage is good': ('building/slang/shader_output.py', 'if stage not in STARTS:', 'if False:', REFUSED),
    'only a shader that computes is good': (
        'building/slang/shader_interface.py', "{'Vertex': 1, 'Fragment': 16, 'GLCompute': 32}", "{'GLCompute': 32}",
        MADE)}
OURS = '''RWStructuredBuffer<int> %(word)s_data;

struct Corner
{
    float4 place : SV_Position;
};

struct Payload
{
    float value;
};

[shader("compute")]
[numthreads(1, 1, 1)]
void %(word)s_count()
{
    %(word)s_data[0] = 1;
}

[shader("vertex")]
Corner %(word)s_place(uint at : SV_VertexID)
{
    Corner corner;

    corner.place = float4(float(at), 0.0, 0.0, 1.0);
    return corner;
}

[shader("fragment")]
float4 %(word)s_paint(Corner corner) : SV_Target
{
    return corner.place;
}
'''
OTHERS = {
    'miss': ('MissKHR', 'void %s(inout Payload payload)\n{\n    payload.value = 0.0;\n}\n'),
    'callable': ('CallableKHR', 'void %s(inout Payload payload)\n{\n    payload.value = 0.0;\n}\n'),
    'raygeneration': ('RayGenerationKHR', 'void %s()\n{\n}\n'),
    'geometry': ('Geometry', '[maxvertexcount(3)]\nvoid %s(triangle Corner corners[3], inout TriangleStream<Corner> '
                 'made)\n{\n    made.Append(corners[0]);\n}\n')}


def holds(draw, world):
    name, word = draw.word(), draw.word()
    path, text = 'src/area/%s.slang' % name, OURS % {'word': word}
    root = world.folder('project', Project(name, (), (
        ('.toolchain/config/artifacts.toml', toml_text({'artifact': [
            {'name': name, 'kind': 'program', 'sources': [path]}]})), (path, text))))
    said = world.run(root, 'build')
    claim(said.status == 0, '%s: %s' % (MADE, said.text[-2000:]))
    asked = draw.order(OTHERS)[:2] if world.aimed != MADE else []
    for stage in asked:
        title, entry = OTHERS[stage]
        put_text(root / path, '%s\n[shader("%s")]\n%s' % (text, stage, entry % (word + '_other')))
        need_refusal(world.run(root, 'build'), REFUSED, 'the entry %s_other of %s.spv is for the stage %s, and the '
                     'tools can start only Vertex, Fragment, GLCompute' % (word, name, title))
    return repr((name, word, asked))
