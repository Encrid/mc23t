// SPDX-FileCopyrightText: 2026 Enkrid
//
// SPDX-License-Identifier: AGPL-3.0-only

// ===============================================================================
//
// graph.zig makes a step of zig for each step of the graph that build_graph
// writes. It has no logic of its own. It is the same for each project, so a
// machine builds it 1 time for each version of zig.
//
// An argument has a kind, a value, and a prefix before the value:
//
// text    A text, as it is.
// file    The path of an input.
// input   The path of an input that is no argument of the program.
// made    The output of an earlier step, which this step waits for.
// folder  The folder of the output of an earlier step.
// placed  The output of an earlier step, which must be in its place before
//         this step begins. It is no argument of the program.
// list    A file that names the output of each of these steps. A command with
//         each of them as an argument can be too long for Windows.
// output  The output of this step, in the cache of zig.
// deps    The file in which the compiler names the headers that it read.
//
// ===============================================================================
const std = @import("std");

pub fn build(b: *std.Build) void {
    const path = b.option([]const u8, "graph", "the graph that build.py writes") orelse @panic("-Dgraph is needed");
    b.dependOnFileContents(.{ .cwd_relative = path });
    const text = std.Io.Dir.cwd().readFileAlloc(b.graph.io, path, b.allocator, .unlimited) catch @panic("the graph is not there");
    const graph = std.json.parseFromSliceLeaky(std.json.Value, b.allocator, text, .{}) catch @panic("the graph is not JSON");
    var made = std.StringHashMap(std.Build.LazyPath).init(b.allocator);
    var placed = std.StringHashMap(*std.Build.Step).init(b.allocator);
    for (graph.object.get("steps").?.array.items) |step| {
        const name = step.object.get("name").?.string;
        const run = b.addSystemCommand(&.{step.object.get("program").?.string});
        run.has_side_effects = step.object.contains("always");
        if (run.has_side_effects) {
            run.expectExitCode(0);
        }
        run.setCwd(.{ .cwd_relative = step.object.get("cwd").?.string });
        for (step.object.get("args").?.array.items) |arg| {
            const kind = arg.object.get("kind").?.string;
            const prefix = arg.object.get("prefix").?.string;
            const value = arg.object.get("value").?.string;
            if (std.mem.eql(u8, kind, "text")) {
                run.addArg(value);
            } else if (std.mem.eql(u8, kind, "file")) {
                run.addPrefixedFileArg(prefix, .{ .cwd_relative = value });
            } else if (std.mem.eql(u8, kind, "input")) {
                run.addFileInput(.{ .cwd_relative = value });
            } else if (std.mem.eql(u8, kind, "made")) {
                run.addPrefixedFileArg(prefix, made.get(value).?);
            } else if (std.mem.eql(u8, kind, "folder")) {
                run.addPrefixedDirectoryArg(prefix, made.get(value).?.dirname());
                run.addFileInput(made.get(value).?);
            } else if (std.mem.eql(u8, kind, "placed")) {
                run.step.dependOn(placed.get(value).?);
            } else if (std.mem.eql(u8, kind, "list")) {
                const paths = b.addOptions();
                var names = std.mem.tokenizeScalar(u8, value, ' ');
                while (names.next()) |one| {
                    paths.addOptionPath(one, made.get(one).?);
                    run.addFileInput(made.get(one).?);
                }
                run.addFileArg(paths.getOutput());
            } else if (std.mem.eql(u8, kind, "output")) {
                made.put(name, run.addPrefixedOutputFileArg(prefix, value)) catch @panic("out of memory");
            } else if (std.mem.eql(u8, kind, "deps")) {
                _ = run.addPrefixedDepFileOutputArg(prefix, value);
            } else {
                @panic("the graph has an argument of an unknown kind");
            }
        }
        if (step.object.get("install")) |install| {
            const step_of = &b.addInstallFile(made.get(name).?, install.string).step;
            placed.put(name, step_of) catch @panic("out of memory");
            b.getInstallStep().dependOn(step_of);
        }
    }
}
