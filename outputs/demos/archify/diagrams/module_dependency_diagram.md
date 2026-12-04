# Module Dependency Diagram — `jsoncpp` (`89e2973c754a`)

- Total modules: `14`
- Resolved runtime import edges: `24`

```mermaid
flowchart LR
    mod_include_json_allocator["include.json.allocator\n91 LOC"]
    mod_include_json_assertions["include.json.assertions\n61 LOC"]
    mod_include_json_config["include.json.config\n150 LOC"]
    mod_include_json_forwards["include.json.forwards\n43 LOC"]
    mod_include_json_json["include.json.json\n15 LOC"]
    mod_include_json_json_features["include.json.json_features\n62 LOC"]
    mod_include_json_reader(("include.json.reader\n437 LOC"))
    mod_include_json_value(("include.json.value\n967 LOC"))
    mod_include_json_version["include.json.version\n27 LOC"]
    mod_include_json_writer(("include.json.writer\n368 LOC"))
    mod_src_lib_json_json_reader(("src.lib_json.json_reader\n2016 LOC"))
    mod_src_lib_json_json_tool["src.lib_json.json_tool\n138 LOC"]
    mod_src_lib_json_json_value["src.lib_json.json_value\n1636 LOC"]
    mod_src_lib_json_json_writer(("src.lib_json.json_writer\n1264 LOC"))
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
