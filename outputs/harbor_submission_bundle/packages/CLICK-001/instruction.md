# CLICK-001: Environment Variable Precedence Profiles

- **Repository:** https://github.com/pallets/click.git
- **Base commit:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1`
- **Difficulty:** medium
- **Feature area:** option / environment variable resolution
- **Extension point:** `click.core.Option`

---

## Description

Click currently supports binding environment variable names to parameters via `envvar` and `Context.auto_envvar_prefix`, but has no profile-aware lookup layer that lets a single environment selector (such as `MYAPP_PROFILE=production`) prioritize profile-prefixed environment variables over unprefixed defaults.

Implement `click.precedence.PrecedenceProfile` (also exported as `click.PrecedenceProfile`) and integrate it with `click.Context` and `click.Option` / `click.Parameter`:
  - `PrecedenceProfile(profile_env_var='MYAPP_PROFILE', prefix_separator='_', profile=None)` resolves `{ACTIVE_PROFILE}_{ENVVAR}` before falling back to `{ENVVAR}`.
  - `Context` accepts `precedence_profile` (also via `context_settings`), inherits it in subcontexts, and records `ctx.meta['precedence_profile']` when an active profile is present.
  - `Option.resolve_envvar_value` and `Parameter.resolve_envvar_value` consult the active profile for both explicit `envvar` and `auto_envvar_prefix` variables, supporting single values, `multiple=True`, and boolean flags.

---

## Acceptance Criteria

- Setting MYAPP_PROFILE=production causes PRODUCTION_PORT to take precedence over PORT
- Active profile name is stored in ctx.meta['precedence_profile']
- Falls back to unprefixed envvar when profile-prefixed variable is absent or empty
- Works across CliRunner invocations with auto_envvar_prefix, multiple=True, and flag options

---

## Test Strategy

Use Click's CliRunner and monkeypatch.setenv to test profile precedence, fallback, auto_envvar_prefix, multi-value options, boolean flags, and ctx.meta['precedence_profile'].

---

## Novelty Verification Evidence

- Target modules ['src/click/precedence.py'] do not exist in baseline
- Symbols ['PrecedenceProfile', 'get_active_profile', 'set_active_profile'] absent from production AST
- Extension hook signatures [('Context', 'precedence_profile'), ('Option', 'resolve_profile')] absent from target classes
- Keywords ['PrecedenceProfile', 'precedence_profile', 'MYAPP_PROFILE'] absent across 17 source files
- Test functions ['test_precedence_profile_cli_override_and_ctx_meta', 'test_precedence_profile_fallback_to_base_envvar', 'test_precedence_profile_auto_envvar_and_multivalue_flag', 'test_precedence_profile_inactive_and_singleton'] absent across 59 test files

---

## Implementation Notes

- Do **not** modify or delete any existing upstream tests.
- Preserve Click's startup import budget (`tests/test_imports.py`) and zero-warning policy.
- Estimated implementation size: ~115 lines of Python.
