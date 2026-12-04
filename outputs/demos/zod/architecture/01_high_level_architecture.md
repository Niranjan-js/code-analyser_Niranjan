# High-Level Architecture — `zod` (`v3.24.2` / `e30870369d5b`)

> Grounded in `13` parsed source modules under `C:\Users\Niranjan\Downloads\niran code evaluater\NIRAN-TASKFORGE-AI\workspace_demos\zod\zod`.

```mermaid
flowchart TB
    subgraph PublicAPI["Public Entry & Interfaces"]
        mod_index["index (src/index.ts)"]
    end
    subgraph CoreEngine["Core Logic & Extension Points"]
        mod_helpers_util(("helpers.util (src/helpers/util.ts)"))
        mod_locales_en(("locales.en (src/locales/en.ts)"))
        mod_types(("types (src/types.ts)"))
        mod_ZodError(("ZodError (src/ZodError.ts)"))
    end
    subgraph SupportModules["Helpers, Utilities & Supporting Modules"]
        mod_errors["errors (src/errors.ts)"]
        mod_external["external (src/external.ts)"]
        mod_helpers_enumUtil["helpers.enumUtil (src/helpers/enumUtil.ts)"]
        mod_helpers_errorUtil["helpers.errorUtil (src/helpers/errorUtil.ts)"]
        mod_helpers_parseUtil["helpers.parseUtil (src/helpers/parseUtil.ts)"]
        mod_helpers_partialUtil["helpers.partialUtil (src/helpers/partialUtil.ts)"]
        mod_helpers_typeAliases["helpers.typeAliases (src/helpers/typeAliases.ts)"]
        mod_standard_schema["standard-schema (src/standard-schema.ts)"]
    end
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
