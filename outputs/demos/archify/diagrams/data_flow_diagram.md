# Data-Flow Diagram — `jsoncpp` (`89e2973c754a`)

Traced directly from AST definitions and resolved module dependencies:
- `include.json.reader.Reader` in `include/json/reader.h:37` (parse)
- `include.json.reader.StructuredError` in `include/json/reader.h:47` (parse)
- `include.json.reader.CharReader` in `include/json/reader.h:245` (parse, newCharReader)
- `include.json.reader.Factory` in `include/json/reader.h:278` (newCharReader, parse)
- `include.json.reader.Impl` in `include/json/reader.h:288` (parse)
- `include.json.reader.CharReaderBuilder` in `include/json/reader.h:314` (newCharReader)
- `include.json.value.Exception` in `include/json/value.h:68` (what, RuntimeError, LogicError, throwRuntimeError)
- `include.json.value.Comments` in `include/json/value.h:658` (get)

```mermaid
sequenceDiagram
    participant Caller as Caller / Test Suite
    participant M0 as src.lib_json.json_reader (src/lib_json/json_reader.cpp)
    participant M1 as src.lib_json.json_writer (src/lib_json/json_writer.cpp)
    participant M2 as include.json.value (include/json/value.h)
    participant M3 as include.json.writer (include/json/writer.h)
    participant M4 as include.json.reader (include/json/reader.h)
    Caller->>M0: parse
    M4->>M2: imports / delegates
    M3->>M2: imports / delegates
    M0->>M4: imports / delegates
    M0->>M2: imports / delegates
    M1->>M3: imports / delegates
    M0-->>Caller: return result / status
```
