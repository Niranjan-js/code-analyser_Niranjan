# Coupling & Complexity Analysis — `click`

## Coupling Metrics (Fan-In / Fan-Out / Martin Instability)

| Module | Fan-In | Fan-Out | Instability |
|---|---:|---:|---:|
| `click.core` | 3 | 11 | 0.786 |
| `click.utils` | 9 | 3 | 0.250 |
| `click` | 3 | 9 | 0.750 |
| `click.termui` | 3 | 7 | 0.700 |
| `click.exceptions` | 7 | 3 | 0.300 |
| `click._compat` | 9 | 1 | 0.100 |
| `click.types` | 3 | 4 | 0.571 |
| `click.parser` | 3 | 3 | 0.500 |
| `click.globals` | 6 | 0 | 0.000 |
| `click.formatting` | 3 | 3 | 0.500 |
| `click.testing` | 0 | 5 | 1.000 |
| `click.shell_completion` | 3 | 2 | 0.400 |
| `click.decorators` | 2 | 3 | 0.600 |
| `click._termui_impl` | 1 | 3 | 0.750 |
| `click._winconsole` | 1 | 1 | 0.500 |
| `click._utils` | 2 | 0 | 0.000 |
| `click._textwrap` | 1 | 1 | 0.500 |

## Complexity Hotspots

| Module | File | LOC | Classes | Functions | Cyclomatic Complexity |
|---|---|---:|---:|---:|---:|
| `click.core` | `src/click/core.py` | 3825 | 11 | 10 | 654 |
| `click.types` | `src/click/types.py` | 1437 | 24 | 6 | 201 |
| `click._termui_impl` | `src/click/_termui_impl.py` | 970 | 3 | 9 | 169 |
| `click.termui` | `src/click/termui.py` | 1024 | 0 | 27 | 118 |
| `click.shell_completion` | `src/click/shell_completion.py` | 796 | 7 | 13 | 88 |
| `click.testing` | `src/click/testing.py` | 796 | 7 | 2 | 88 |
| `click._compat` | `src/click/_compat.py` | 590 | 3 | 27 | 117 |
| `click.utils` | `src/click/utils.py` | 676 | 3 | 13 | 88 |
| `click.parser` | `src/click/parser.py` | 533 | 4 | 4 | 90 |
| `click.decorators` | `src/click/decorators.py` | 625 | 0 | 22 | 70 |
| `click.exceptions` | `src/click/exceptions.py` | 378 | 12 | 2 | 60 |
| `click.formatting` | `src/click/formatting.py` | 320 | 1 | 4 | 48 |
| `click._winconsole` | `src/click/_winconsole.py` | 292 | 4 | 5 | 40 |
| `click._textwrap` | `src/click/_textwrap.py` | 188 | 1 | 1 | 43 |
| `click` | `src/click/__init__.py` | 144 | 0 | 1 | 8 |
