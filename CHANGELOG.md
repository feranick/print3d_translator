# Changelog

All notable changes to `print3d_translator` (`p3dt`) are documented in this file.
Versions follow `YYYY.MM.DD.N` (date + incremental release number), with the single source of truth in `print3d_translator/__init__.py`.

## 2026.11.28.4
- **Faster plate pictures (`thumbs.py`)**: the rasterizer no longer draws one triangle at a time in Python. Triangles are grouped by the size of their pixel bounding box and each group is tested against its pixels at once; per pixel the nearest wins, and on equal depth the triangle drawn first (kept across batches), so the pictures are pixel-identical to before. Panda (501,000 triangles): 6.2 s -> 0.1-0.2 s per view; 12 A350 parts (608,000 triangles): all five pictures in 0.5 s (was about 13 s). `CANDIDATES` bounds one batch's memory. On the Mac: picture time panda 14.8 -> 0.39 s, CAT 17.2 -> 0.35 s, cabin C2 0.32 -> 0.21 s; checking a plate now takes 1.5-2.3 s instead of 17-19 s, and all 15 pictures of the three plates are byte-identical to 2026.11.28.3's.
- **Tests**: `tests/thumbs_reference.py` keeps the one-by-one rasterizer; `test_vectorized_raster_equals_one_by_one` compares every image (top and isometric views, with and without culling, z ties, mixed triangle sizes, several batches).

## 2026.11.28.3
- **Validator decomposition (`format.py`)**: Split `validate_study()` into focused per-section helpers (`_validate_printer`, `_validate_filaments`, `_validate_objects`, `_validate_run_and_layout`, `_validate_accept`, `_validate_intent_schedule`, `_validate_profiles`).
- **Checker decomposition (`check.py`)**: Extracted `_bounds()`, `_layers()`, and `_tools()` from `check_gcode()` to mirror existing `_temperatures()`, `_volume()`, `_footprint()`, and `_support()`.
- **G-code parser decomposition (`gcode.py`)**: Extracted `_scan_blocks()` (Pass 0 header/config/footer/marker scan) and `_parse_temp_cmd()` from `parse()` while keeping the hot move loop inline.

## 2026.11.28.2
- **Vendor caching & faster profile flattening (`profiles.py`)**: Added `get_vendor()` cached by `(resolved root, vendor, mtime_ns, ino)` on `<vendor>.json` (used by `api._vendor()` and `runner.prepare()`) and replaced JSON round-trip cloning in `Vendor.flatten()` with `copy.deepcopy`.
- **Deduplicated archive I/O & observability (`runner.py`)**: Eliminated redundant `gcode3mf.read()` calls and repeated G-code UTF-8 decodes in `_run_once()`, added `seconds.check_phases` (`thumbs`, `finalize`, `parse`, `checks`), and removed a leftover dead `if True:` branch in `_load_parts()`.
- **Tests**: Added unit tests for `get_vendor()` cache hit/invalidation and `Vendor.flatten()` deep-copy isolation.

## 2026.11.28.1
- **Single-source version**: `pyproject.toml` now reads `version` dynamically from `print3d_translator.__version__` (`[tool.setuptools.dynamic]`), and stale per-module `Version:` docstring headers have been removed across all modules.
- **Leaf I/O utilities (`io_util.py`)**: Extracted pure-stdlib atomic `write_json` (eliminating double JSON serialization in `runner.py`), `read_json`, `clean`, `first`, `to_float`, `split_list`, and `as_list` into `print3d_translator/io_util.py`, wired across `runner.py`, `api.py`, `check.py`, `profiles.py`, `settings.py`, `viewer.py`, and `orca.py` (with backward-compatible aliases).
- **Hygiene & tests**: Added `tests/test_io_util.py`, moved release history from `README.md` into `CHANGELOG.md`, and cleared all `pyflakes` warnings in `format.py` and `geometry.py`.

## 2026.11.23.1
- Pinned to OrcaSlicer 2.5.2 (a maintenance release: slicing-crash fixes, per-filament prime volume for Bambu's prime tower). Setting names identical to 2.5.1 (995); Bambu vendor profiles unchanged (02.08.00.16). Checked on the Mac: bench 3/3, cabin C2, the painted panda and the CAT keychain give the same results as on 2.5.1 (prime tower, flushes, tool changes, grams, times to 1 s), all reliable. One visible change: the G-code's first-layer time now covers the first layer itself (C2: 592 s, was 313 s, which was mostly the start G-code), so `slice_info first_layer_time` changes too.

## 2026.11.18.1
- **Sandboxed MCP clients** (the Gemini Mac app): settings from `~/.config/p3dt/config.json` (`p3dt config KEY=VALUE`; the environment wins); where the background worker may not be started the studies run in the server's process (`worker` says so; `P3DT_IN_PROCESS=1`); OrcaSlicer refused -> `NOT_PERMITTED` with the fix; the handshake reports p3dt's version; `tools/mcp_handshake.py` times a server's startup (0.2 s).

## 2026.11.16.2
- **Colour-painted 3MF objects** (`from_3mf.paint` auto/keep/drop): painted objects are sliced from a trimmed copy of the 3MF, paint included; paint filaments remapped by `filament_map`; new check `paint_applied`; dropped paint is a warning and an unreliable result unless accepted. OrcaSlicer's own flush matrix (its log) is the reference where it recomputes it.

## 2026.11.16.1
- **Flush volumes** (from a contaminated print: black -> white purged 201 mm^3 instead of 670). The colour-based matrix is written with `flush_multiplier` 1 (OrcaSlicer's default 0.3 under-purges); `intent.flush` (`auto`, a multiplier, `max`); `from_3mf.flush` (`keep`, or a warning when the project purges more); new check `flush_adequacy` per transition (soft; hard below half the minimum; acceptable); `estimate.tool_changes`. Fixed: a one-part object from a 3MF lost its filament (it took filament 1).

## 2026.11.14.3
- First P2S multi-filament comparison with OrcaSlicer 2.5.1's GUI (cabin C2, two PLA colours): 69 same, 4 close (time 5 s, volumes 0.2 mm^3), 1 difference: the CLI writes `filament_maps` "1" for two filaments, the GUI "1 1". `finalize()` now writes one value per filament in `slice_info`, `model_settings` and `project_settings`, as the GUI does.
- `tools` with `color_changes`: a layer takes the new filament when its middle is above the change's z, as OrcaSlicer assigns height ranges (a change at exactly a layer top was reported as wrong filament).

## 2026.11.14.2
- **H2D support removed** (only the P2S can be tested here). A multi-extruder printer is refused with a clear message; `filaments[].extruder`, the filament -> extruder map, per-extruder areas (placement and `bounds`), `shared_nozzle`, the `filament_map` archive check and the per-extruder `nozzle_volume_type` are gone. The last version with H2D is the git tag `h2d-last` (branch `h2d`); `docs/H2D.md` lists what was removed and what was learned.
- Benchmark `h2d_two_filaments` -> `p2s_two_filaments`.
- `tools/compare_bambu.py`: multi-filament comparison (filament maps, layer filament lists, tool changes, flushes, prime tower, grams, settings) with a verdict per row, and an HTML report.

## 2026.11.14.1
- Pinned to OrcaSlicer 2.5.1 (Bambu vendor profiles unchanged: 02.08.00.16). The OrcaSlicer version is cached per executable and its modification time, so a running MCP server sees an update. One version-independent profile checkout (`~/Software/orcaslicer-src`, switched by tag); update procedure in "OrcaSlicer versions".

## 2026.11.11.7
- `status` shows the Python in use and, when build123d-translator is missing from it, how to install it there (the MCP server runs from the project's `.venv`, not the shell's Python).

## 2026.11.11.6
- Pinned to OrcaSlicer 2.5.0 (2.4.2's setting names kept in `data/orca_keys-2.4.2.json`). `status` and every run compare the vendor version of the JSON profiles read with the installed OrcaSlicer's (its compiled `BBL.opc`), and warn on a mismatch. Verified on the Mac: bench 3/3 on 2.5.0 and 2.4.2; the cabin plates, the colour change with a pause, and A350 plate 1 give the same results on both.

## 2026.11.11.5
- OrcaSlicer 2.5 support:
  - **Profile `include` templates** are flattened. At each level they override what is inherited, and the profile's own keys override them. Without this, 2.5's P2S profile fell back to a generic start G-code with no AMS filament load.
  - **Idle-nozzle pre-heating and pre-cooling** (`M104 T<nozzle> S.. N0`) is read as `nozzle_standby`, not as a printing temperature.
  - **Settings round-trip**: `100` = `100%`; a yes/no turned into a choice (`0` = `disabled`); per-filament lists written back to back; profile values that OrcaSlicer's own definitions reject are reported in `normalized_by_orca`, not failed.

## 2026.11.11.4
- Toward OrcaSlicer 2.5: setting names per OrcaSlicer version (`data/orca_keys-<version>.json`, `tools/orca_keys.py PrintConfig.cpp <version>`); a clear error when an install ships only compiled profiles (`.opc`).

## 2026.11.11.3
- A given OrcaSlicer uses only its own profiles (with OrcaSlicer 2.5.0 the profiles of the 2.4.2 install were picked up silently).

## 2026.11.11.2
- Checked on the Mac (OrcaSlicer 2.4.2): parts with their own filaments (cabin C2, from 3MF and from `parts`), pauses, colour changes, A350 plate 1 from the project. Fixes: height ranges carry their `layer_height` (OrcaSlicer 2.4.2 crashes in `layer_height_profile_from_ranges` without it); a top too thin to print is judged by the next layer's width (less than a line), not area; a bridge run whose path ends within a line of what is below is anchored, and "starts in mid-air" only when nothing is printed below within the measured margin; per-object settings validated against all of OrcaSlicer's process keys (`brim_type` was dropped); footprint measures support against the nearest object.

## 2026.11.11.1
- From a real job (an A350 model, 38 parts on 6 plates): objects of several `parts`, each with its own filament (merged by OrcaSlicer through `assemble_index`); 3MF part filaments kept (`filament_map`); `from_3mf` with plate selection, project positions and per-object `settings`; `threemf.py` (about 3x faster; modifiers no longer read as solids); `intent.color_changes` and `intent.pauses` (pauses inserted into the file that is checked, MD5 rewritten, hard check `pauses`); -101 explained as OrcaSlicer's toolpath-conflict check, on any printer, naming the two objects and their gap, and `needed` falls back from tree to normal supports; `closed_mesh` compares exact positions first, allows touching shells, gives bad-edge positions, and is hard only for holes or more than 10 bad edges; placement on silhouettes with `layout` (`first_layer` + 3D check, `gap`, `brims_may_overlap`) and centre -> bottom-left -> shelves; `accept`; layers, tools, volume, footprint and supports checked per object with its own settings; `top_slivers`; study-name length in the validation message.

## 2026.10.30.2
- `intent.supports: "needed"`: slices without supports, and again with tree supports only if `unsupported_extrusion` fails. The first slice is kept in `no_supports/`; `supports_decision` in the result. `fake_orca` mode `overhang`.

## 2026.10.30.1
- Normal supports print support-only layers at their own heights (`independent_support_layer_height`): `layers` counts them apart, `unsupported_extrusion` compares with the part's previous layer plus support within 4 layer heights (was: 51 m of false "mid-air" on the cradle with normal supports). `tools/support_corpus.py` scans finished studies.

## 2026.10.29.2
- Support messages: "more than N mm" when the distance passes the computed window; pre-slice warnings name what they found; chamfer slivers left out of `unsupported_regions`. Checked on the Mac through MCP (cradle: none and flat unreliable, tree reliable).

## 2026.10.29.1
- Support detection (`supports.py`): hard check `unsupported_extrusion` on the slice, soft `long_bridges`; `unsupported_regions` replaces `overhang` before slicing; unsupported toolpaths drawn red in the 3D view; `examples/cradle.stl`.

## 2026.10.24.10
- 3D view (`viewer.py`): study key `view`, `p3dt view`, MCP tool `make_view`.

## 2026.10.24.9
- S4 against OrcaSlicer's GUI exports. The G-code is equivalent. `gcode3mf.finalize()` and `thumbs.py` make the archive match the GUI's: plate pictures with the skip-object pick image, `model_settings` entries, per-extruder `nozzle_volume_type`, `first_layer_time` from the header. Soft check `thumbnails`; the plate name matches the GUI ("").

## 2026.10.24.8
- b3dt -> p3dt chain tested on the Mac (bracket on P2S/H2S/H2D; a shelf with tree supports and without); `examples/s4_bracket.step`, `overhang_shelf.step`, `goals.json`; `slice_info` `first_layer_time` garbage reset; `tools/compare_bambu.py` (S4).

## 2026.10.24.7
- From the first full runs on the Mac:
  - the bed check follows `by_first_filament` per layer;
  - `estimates` compares totals including firmware flushes (`;VG1` in `VFLUSH`);
  - `bed_vs_filaments` uses the hottest bed of the print;
  - MCP and CLI return compact summaries (the full JSON stays on disk);
  - an explicit `P3DT_ORCA_PROFILES` has no fallback;
  - the fake OrcaSlicer's crash mode uses SIGKILL, so macOS writes no crash report.

## 2026.10.24.6
- `geometry.py` (STEP/b3dt/STL/3MF loading, orientation, checks before slicing), `placement.py` (parts and prime tower: fixes the off-bed tower on the P2S), `format.py` (study format and validation with OrcaSlicer's filament-compatibility rule), `runner.py`, `api.py`, `cli.py`, `mcp_server.py`, benchmarks, `allow_mix_temp`; fake OrcaSlicer and end-to-end tests.

## 2026.10.24.5
- Soft checks `shared_nozzle` and `bed_vs_filaments`; a filament map shorter than the filament list is padded with its first value, as OrcaSlicer does.

## 2026.10.24.4
- Fix: every filament gets a `filament_colour` (the study's, or a distinct default with a warning). Without one, OrcaSlicer 2.4.2's CLI skips the flush-volume matrix and crashes (SIGSEGV) on any plate with 2+ filaments. Spike case P2S PLA + PETG with `--allow-mix-temp`.

## 2026.10.24.3
- `gcode.py` (streaming G-code reader), `gcode3mf.py` (archive checks, settings round trip, `printer_model_id` patch), `check.py`; scipy dependency; spike cases to narrow down the H2D PLA + PETG crash.

## 2026.10.24.2
- `orca.py` (find, version, command with the assemble list, run in a process group with timeout and cancel, exit codes with fixes); `mesh.py`; `tools/spike.py`; tests with a fake OrcaSlicer and one real slice.

## 2026.10.24.1
- Project skeleton; profile resolver (`profiles.py`) with intent and overrides; OrcaSlicer key data (2.4.2); tests on a hand-written profile tree and on the real profiles.
