```mermaid
flowchart TD
    mod_include_json_allocator["include.json.allocator"]
    mod_include_json_assertions["include.json.assertions"]
    mod_include_json_config["include.json.config"]
    mod_include_json_forwards["include.json.forwards"]
    mod_include_json_json["include.json.json"]
    mod_include_json_json_features["include.json.json_features"]
    mod_include_json_reader(("include.json.reader"))
    mod_include_json_value(("include.json.value"))
    mod_include_json_version["include.json.version"]
    mod_include_json_writer(("include.json.writer"))
    mod_src_lib_json_json_reader(("src.lib_json.json_reader"))
    mod_src_lib_json_json_tool["src.lib_json.json_tool"]
    mod_src_lib_json_json_value["src.lib_json.json_value"]
    mod_src_lib_json_json_writer(("src.lib_json.json_writer"))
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
