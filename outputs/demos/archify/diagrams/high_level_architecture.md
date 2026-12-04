# High-Level Architecture — `jsoncpp` (`1.9.6` / `89e2973c754a`)

> Grounded in `14` parsed source modules under `C:\Users\Niranjan\Downloads\niran code evaluater\NIRAN-TASKFORGE-AI\workspace_demos\jsoncpp\jsoncpp`.

```mermaid
flowchart TB
    subgraph PublicAPI["Public Entry & Interfaces"]
        mod_include_json_allocator["include.json.allocator (include/json/allocator.h)"]
        mod_include_json_assertions["include.json.assertions (include/json/assertions.h)"]
        mod_include_json_config["include.json.config (include/json/config.h)"]
        mod_include_json_forwards["include.json.forwards (include/json/forwards.h)"]
        mod_include_json_json["include.json.json (include/json/json.h)"]
        mod_include_json_json_features["include.json.json_features (include/json/json_features.h)"]
        mod_include_json_reader["include.json.reader (include/json/reader.h)"]
        mod_include_json_value["include.json.value (include/json/value.h)"]
        mod_include_json_version["include.json.version (include/json/version.h)"]
        mod_include_json_writer["include.json.writer (include/json/writer.h)"]
    end
    subgraph CoreEngine["Core Logic & Extension Points"]
        mod_src_lib_json_json_reader(("src.lib_json.json_reader (src/lib_json/json_reader.cpp)"))
        mod_src_lib_json_json_value(("src.lib_json.json_value (src/lib_json/json_value.cpp)"))
        mod_src_lib_json_json_writer(("src.lib_json.json_writer (src/lib_json/json_writer.cpp)"))
    end
    subgraph SupportModules["Helpers, Utilities & Supporting Modules"]
        mod_src_lib_json_json_tool["src.lib_json.json_tool (src/lib_json/json_tool.h)"]
    end
    mod_include_json_assertions --> mod_include_json_config
    mod_include_json_config --> mod_include_json_allocator
    mod_include_json_config --> mod_include_json_version
    mod_include_json_forwards --> mod_include_json_config
    mod_include_json_json --> mod_include_json_config
    mod_include_json_json --> mod_include_json_json_features
    mod_include_json_json --> mod_include_json_reader
    mod_include_json_json --> mod_include_json_value
    mod_include_json_json --> mod_include_json_writer
    mod_include_json_json_features --> mod_include_json_forwards
    mod_include_json_reader --> mod_include_json_json_features
    mod_include_json_reader --> mod_include_json_value
    mod_include_json_value --> mod_include_json_forwards
    mod_include_json_writer --> mod_include_json_value
    mod_src_lib_json_json_reader --> mod_include_json_assertions
    mod_src_lib_json_json_reader --> mod_include_json_reader
    mod_src_lib_json_json_reader --> mod_include_json_value
    mod_src_lib_json_json_reader --> mod_src_lib_json_json_tool
    mod_src_lib_json_json_tool --> mod_include_json_config
    mod_src_lib_json_json_value --> mod_include_json_assertions
    mod_src_lib_json_json_value --> mod_include_json_value
    mod_src_lib_json_json_value --> mod_include_json_writer
    mod_src_lib_json_json_writer --> mod_include_json_writer
    mod_src_lib_json_json_writer --> mod_src_lib_json_json_tool
```
