# Coupling & Complexity Analysis — `jsoncpp`

## Coupling Metrics (Fan-In / Fan-Out / Martin Instability)

| Module | Fan-In | Fan-Out | Instability |
|---|---:|---:|---:|
| `include.json.value` | 5 | 1 | 0.167 |
| `include.json.config` | 4 | 2 | 0.333 |
| `include.json.json` | 0 | 5 | 1.000 |
| `src.lib_json.json_reader` | 0 | 4 | 1.000 |
| `include.json.writer` | 3 | 1 | 0.250 |
| `include.json.reader` | 2 | 2 | 0.500 |
| `src.lib_json.json_value` | 0 | 3 | 1.000 |
| `src.lib_json.json_tool` | 2 | 1 | 0.333 |
| `include.json.json_features` | 2 | 1 | 0.333 |
| `include.json.forwards` | 2 | 1 | 0.333 |
| `include.json.assertions` | 2 | 1 | 0.333 |
| `src.lib_json.json_writer` | 0 | 2 | 1.000 |
| `include.json.version` | 1 | 0 | 0.000 |
| `include.json.allocator` | 1 | 0 | 0.000 |

## Complexity Hotspots

| Module | File | LOC | Classes | Functions | Cyclomatic Complexity |
|---|---|---:|---:|---:|---:|
| `src.lib_json.json_reader` | `src/lib_json/json_reader.cpp` | 2016 | 6 | 1 | 411 |
| `src.lib_json.json_value` | `src/lib_json/json_value.cpp` | 1636 | 0 | 19 | 336 |
| `src.lib_json.json_writer` | `src/lib_json/json_writer.cpp` | 1264 | 2 | 16 | 214 |
| `include.json.value` | `include/json/value.h` | 967 | 13 | 8 | 30 |
| `include.json.reader` | `include/json/reader.h` | 437 | 9 | 1 | 4 |
| `include.json.writer` | `include/json/writer.h` | 368 | 7 | 0 | 12 |
| `include.json.config` | `include/json/config.h` | 150 | 0 | 0 | 25 |
| `src.lib_json.json_tool` | `src/lib_json/json_tool.h` | 138 | 0 | 4 | 19 |
| `include.json.allocator` | `include/json/allocator.h` | 91 | 2 | 6 | 2 |
| `include.json.assertions` | `include/json/assertions.h` | 61 | 0 | 0 | 9 |
| `include.json.json_features` | `include/json/json_features.h` | 62 | 1 | 0 | 2 |
| `include.json.forwards` | `include/json/forwards.h` | 43 | 0 | 0 | 2 |
| `include.json.version` | `include/json/version.h` | 27 | 0 | 0 | 2 |
| `include.json.json` | `include/json/json.h` | 15 | 0 | 0 | 1 |
