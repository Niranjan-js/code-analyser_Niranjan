# Architecture Diagnosis — `jsoncpp` (`1.9.6`)

- **Verified Baseline SHA:** `89e2973c754a9c02a49974d839779b151e95afd6`
- **Modules Analyzed:** `14`
- **Extension Points Discovered:** `22`

## Key Architectural Findings

- **[MEDIUM] complexity-concentration** (`src/lib_json/json_reader.cpp:1-2016`): `src.lib_json.json_reader` concentrates 2016 LOC and cyclomatic complexity 411 (6 classes), making isolated helper modules or thin hooks safer than monolithic additions.
- **[INFO] extension-surface** (`jsoncpp`): Identified 22 AST extension point(s) including include.json.reader.Reader, include.json.reader.StructuredError, include.json.reader.CharReader, include.json.reader.Factory, include.json.reader.Impl.

## Grounded Extension Points

- `include.json.reader.Reader` (`include/json/reader.h:37`) — hooks: `parse`
- `include.json.reader.StructuredError` (`include/json/reader.h:47`) — hooks: `parse`
- `include.json.reader.CharReader` (`include/json/reader.h:245`) — hooks: `parse, newCharReader`
- `include.json.reader.Factory` (`include/json/reader.h:278`) — hooks: `newCharReader, parse`
- `include.json.reader.Impl` (`include/json/reader.h:288`) — hooks: `parse`
- `include.json.reader.CharReaderBuilder` (`include/json/reader.h:314`) — hooks: `newCharReader`
- `include.json.value.Exception` (`include/json/value.h:68`) — hooks: `what, RuntimeError, LogicError, throwRuntimeError, throwLogicError`
- `include.json.value.Comments` (`include/json/value.h:658`) — hooks: `get`
- `include.json.value.ValueIteratorBase` (`include/json/value.h:770`) — hooks: `key, index, name, JSONCPP_DEPRECATED, memberName`
- `include.json.writer.StreamWriter` (`include/json/writer.h:42`) — hooks: `write, newStreamWriter`
- `include.json.writer.Factory` (`include/json/writer.h:59`) — hooks: `newStreamWriter`
- `include.json.writer.StreamWriterBuilder` (`include/json/writer.h:90`) — hooks: `newStreamWriter, write`
- `include.json.writer.Writer` (`include/json/writer.h:151`) — hooks: `write`
- `include.json.writer.FastWriter` (`include/json/writer.h:171`) — hooks: `write`
- `include.json.writer.StyledWriter` (`include/json/writer.h:230`) — hooks: `write`
- `include.json.writer.StyledStreamWriter` (`include/json/writer.h:298`) — hooks: `write`
- `src.lib_json.json_reader.OurFeatures` (`src/lib_json/json_reader.cpp:853`) — hooks: `parse`
- `src.lib_json.json_reader.OurReader` (`src/lib_json/json_reader.cpp:876`) — hooks: `parse`
- `src.lib_json.json_reader.OurCharReader` (`src/lib_json/json_reader.cpp:1845`) — hooks: `parse`
- `src.lib_json.json_reader.OurImpl` (`src/lib_json/json_reader.cpp:1853`) — hooks: `parse`
- `src.lib_json.json_writer.CommentStyle` (`src/lib_json/json_writer.cpp:874`) — hooks: `write`
- `src.lib_json.json_writer.BuiltStyledStreamWriter` (`src/lib_json/json_writer.cpp:883`) — hooks: `write`
