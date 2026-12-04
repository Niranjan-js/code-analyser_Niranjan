# Data-Flow Diagram — `zod` (`e30870369d5b`)

Traced directly from AST definitions and resolved module dependencies:
- `types.ZodType` in `src/types.ts:169` (_parseSync, _parseAsync, parse, safeParse)
- `types.ZodString` in `src/types.ts:773` (_parse)
- `types.ZodNumber` in `src/types.ts:1416` (_parse)
- `types.ZodBigInt` in `src/types.ts:1701` (_parse)
- `types.ZodBoolean` in `src/types.ts:1910` (_parse)
- `types.ZodDate` in `src/types.ts:1956` (_parse, _addCheck)
- `types.ZodSymbol` in `src/types.ts:2090` (_parse)
- `types.ZodUndefined` in `src/types.ts:2125` (_parse)

```mermaid
sequenceDiagram
    participant Caller as Caller / Test Suite
    participant M0 as types (src/types.ts)
    participant M1 as locales.en (src/locales/en.ts)
    participant M2 as helpers.util (src/helpers/util.ts)
    participant M3 as ZodError (src/ZodError.ts)
    participant M4 as helpers.parseUtil (src/helpers/parseUtil.ts)
    Caller->>M0: _parseSync
    M3->>M2: imports / delegates
    M4->>M1: imports / delegates
    M1->>M3: imports / delegates
    M1->>M2: imports / delegates
    M0->>M2: imports / delegates
    M0-->>Caller: return result / status
```
