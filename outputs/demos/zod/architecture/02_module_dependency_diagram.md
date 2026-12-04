# Module Dependency Diagram — `zod` (`e30870369d5b`)

- Total modules: `13`
- Resolved runtime import edges: `20`

```mermaid
flowchart LR
    mod_errors["errors\n13 LOC"]
    mod_external["external\n6 LOC"]
    mod_helpers_enumUtil["helpers.enumUtil\n19 LOC"]
    mod_helpers_errorUtil["helpers.errorUtil\n7 LOC"]
    mod_helpers_parseUtil["helpers.parseUtil\n192 LOC"]
    mod_helpers_partialUtil["helpers.partialUtil\n78 LOC"]
    mod_helpers_typeAliases["helpers.typeAliases\n9 LOC"]
    mod_helpers_util["helpers.util\n220 LOC"]
    mod_index["index\n4 LOC"]
    mod_locales_en["locales.en\n150 LOC"]
    mod_standard_schema["standard-schema\n119 LOC"]
    mod_types(("types\n5477 LOC"))
    mod_ZodError["ZodError\n342 LOC"]
    mod_ZodError --> mod_helpers_typeAliases
    mod_ZodError --> mod_helpers_util
    mod_errors --> mod_locales_en
    mod_external --> mod_ZodError
    mod_external --> mod_errors
    mod_external --> mod_helpers_parseUtil
    mod_external --> mod_helpers_typeAliases
    mod_external --> mod_helpers_util
    mod_external --> mod_types
    mod_helpers_parseUtil --> mod_errors
    mod_helpers_parseUtil --> mod_locales_en
    mod_index --> mod_external
    mod_locales_en --> mod_ZodError
    mod_locales_en --> mod_helpers_util
    mod_types --> mod_errors
    mod_types --> mod_helpers_enumUtil
    mod_types --> mod_helpers_errorUtil
    mod_types --> mod_helpers_partialUtil
    mod_types --> mod_helpers_typeAliases
    mod_types --> mod_helpers_util
```
