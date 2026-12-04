# Coupling & Complexity Analysis — `zod`

## Coupling Metrics (Fan-In / Fan-Out / Martin Instability)

| Module | Fan-In | Fan-Out | Instability |
|---|---:|---:|---:|
| `types` | 1 | 6 | 0.857 |
| `external` | 1 | 6 | 0.857 |
| `locales.en` | 2 | 2 | 0.500 |
| `helpers.util` | 4 | 0 | 0.000 |
| `errors` | 3 | 1 | 0.250 |
| `ZodError` | 2 | 2 | 0.500 |
| `helpers.typeAliases` | 3 | 0 | 0.000 |
| `helpers.parseUtil` | 1 | 2 | 0.667 |
| `index` | 0 | 1 | 1.000 |
| `helpers.partialUtil` | 1 | 0 | 0.000 |
| `helpers.errorUtil` | 1 | 0 | 0.000 |
| `helpers.enumUtil` | 1 | 0 | 0.000 |
| `standard-schema` | 0 | 0 | 0.000 |

## Complexity Hotspots

| Module | File | LOC | Classes | Functions | Cyclomatic Complexity |
|---|---|---:|---:|---:|---:|
| `types` | `src/types.ts` | 5477 | 39 | 16 | 394 |
| `ZodError` | `src/ZodError.ts` | 342 | 1 | 0 | 20 |
| `helpers.util` | `src/helpers/util.ts` | 220 | 0 | 1 | 32 |
| `locales.en` | `src/locales/en.ts` | 150 | 0 | 0 | 33 |
| `helpers.parseUtil` | `src/helpers/parseUtil.ts` | 192 | 1 | 1 | 19 |
| `standard-schema` | `src/standard-schema.ts` | 119 | 0 | 0 | 1 |
| `helpers.partialUtil` | `src/helpers/partialUtil.ts` | 78 | 0 | 0 | 1 |
| `helpers.enumUtil` | `src/helpers/enumUtil.ts` | 19 | 0 | 0 | 1 |
| `errors` | `src/errors.ts` | 13 | 0 | 2 | 1 |
| `helpers.errorUtil` | `src/helpers/errorUtil.ts` | 7 | 0 | 0 | 2 |
| `helpers.typeAliases` | `src/helpers/typeAliases.ts` | 9 | 0 | 0 | 1 |
| `external` | `src/external.ts` | 6 | 0 | 0 | 1 |
| `index` | `src/index.ts` | 4 | 0 | 0 | 1 |
