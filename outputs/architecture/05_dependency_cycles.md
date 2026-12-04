# Dependency Cycle Analysis — `click`

- **Runtime import edges analyzed:** `59`
- **Strongly connected cycles detected:** `3`

1. `click._compat <-> click._winconsole`
2. `click.exceptions <-> click.utils`
3. `click <-> click.core <-> click.decorators <-> click.formatting <-> click.parser <-> click.shell_completion <-> click.termui <-> click.types`
