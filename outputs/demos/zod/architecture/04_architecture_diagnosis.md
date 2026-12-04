# Architecture Diagnosis — `zod` (`v3.24.2`)

- **Verified Baseline SHA:** `e30870369d5b8f31ff4d0130d4439fd997deb523`
- **Modules Analyzed:** `13`
- **Extension Points Discovered:** `37`

## Key Architectural Findings

- **[MEDIUM] complexity-concentration** (`src/types.ts:1-5477`): `types` concentrates 5477 LOC and cyclomatic complexity 394 (39 classes), making isolated helper modules or thin hooks safer than monolithic additions.
- **[INFO] extension-surface** (`zod`): Identified 37 AST extension point(s) including types.ZodType, types.ZodString, types.ZodNumber, types.ZodBigInt, types.ZodBoolean.

## Grounded Extension Points

- `types.ZodType` (`src/types.ts:169`) — hooks: `_parseSync, _parseAsync, parse, safeParse`
- `types.ZodString` (`src/types.ts:773`) — hooks: `_parse`
- `types.ZodNumber` (`src/types.ts:1416`) — hooks: `_parse`
- `types.ZodBigInt` (`src/types.ts:1701`) — hooks: `_parse`
- `types.ZodBoolean` (`src/types.ts:1910`) — hooks: `_parse`
- `types.ZodDate` (`src/types.ts:1956`) — hooks: `_parse, _addCheck`
- `types.ZodSymbol` (`src/types.ts:2090`) — hooks: `_parse`
- `types.ZodUndefined` (`src/types.ts:2125`) — hooks: `_parse`
- `types.ZodNull` (`src/types.ts:2164`) — hooks: `_parse`
- `types.ZodAny` (`src/types.ts:2197`) — hooks: `_parse`
- `types.ZodUnknown` (`src/types.ts:2222`) — hooks: `_parse`
- `types.ZodNever` (`src/types.ts:2248`) — hooks: `_parse`
- `types.ZodVoid` (`src/types.ts:2277`) — hooks: `_parse`
- `types.ZodArray` (`src/types.ts:2324`) — hooks: `_parse`
- `types.ZodObject` (`src/types.ts:2572`) — hooks: `_parse`
- `types.ZodUnion` (`src/types.ts:3088`) — hooks: `_parse`
- `types.ZodDiscriminatedUnion` (`src/types.ts:3270`) — hooks: `_parse`
- `types.ZodIntersection` (`src/types.ts:3460`) — hooks: `_parse`
- `types.ZodTuple` (`src/types.ts:3579`) — hooks: `_parse`
- `types.ZodRecord` (`src/types.ts:3697`) — hooks: `_parse`
- `types.ZodMap` (`src/types.ts:3796`) — hooks: `_parse`
- `types.ZodSet` (`src/types.ts:3903`) — hooks: `_parse`
- `types.ZodFunction` (`src/types.ts:4038`) — hooks: `_parse`
- `types.ZodLazy` (`src/types.ts:4223`) — hooks: `_parse`
- `types.ZodLiteral` (`src/types.ts:4262`) — hooks: `_parse`
- `types.ZodEnum` (`src/types.ts:4345`) — hooks: `_parse`
- `types.ZodNativeEnum` (`src/types.ts:4456`) — hooks: `_parse`
- `types.ZodPromise` (`src/types.ts:4525`) — hooks: `_parse`
- `types.ZodEffects` (`src/types.ts:4613`) — hooks: `_parse`
- `types.ZodOptional` (`src/types.ts:4797`) — hooks: `_parse`
- `types.ZodNullable` (`src/types.ts:4841`) — hooks: `_parse`
- `types.ZodDefault` (`src/types.ts:4884`) — hooks: `_parse`
- `types.ZodCatch` (`src/types.ts:4938`) — hooks: `_parse`
- `types.ZodNaN` (`src/types.ts:5026`) — hooks: `_parse`
- `types.ZodBranded` (`src/types.ts:5068`) — hooks: `_parse`
- `types.ZodPipeline` (`src/types.ts:5102`) — hooks: `_parse`
- `types.ZodReadonly` (`src/types.ts:5197`) — hooks: `_parse`
