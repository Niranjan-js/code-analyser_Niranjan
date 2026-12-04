# NIRAN TASKFORGE AI — Independent Clean-Clone Audit Report (`click` @ `8.5.1`)

- **Verified SHA:** `cf19179e8e2fd54c601378cec9e0d21bb12b6fb1` (clean working tree)
- **Upstream Baseline Pytest:** `rc=0` (`2350` passed, `108` skipped, `1` xfailed)
- **Tasks Audited:** `5/5` | **NOP:** `5/5` | **ORACLE:** `5/5` | **Harbor Schema:** `5/5`
- **Total Mutants Killed:** `25/25` (`100.00%`)

## Task Summary
| Task | Extension Point | Max Semantic Sim | NOP | ORACLE (Feat+P2P) | Mutants Killed | Harbor Schema | Patch SHA-256 (prefix) |
|---|---|---:|---|---|---|---|---|
| `CLICK-001` | `click.core.Option` | `0.396` | `True` (4 fail/0 err) | `True` (4+40) | `5/5` (`1.0`) | `True` (`0` lint) | `67cbf6c5c191` |
| `CLICK-002` | `click.decorators` | `0.185` | `True` (3 fail/0 err) | `True` (3+40) | `8/8` (`1.0`) | `True` (`0` lint) | `c3b8b7748fc3` |
| `CLICK-003` | `click.core.Context` | `0.247` | `True` (3 fail/0 err) | `True` (3+40) | `3/3` (`1.0`) | `True` (`0` lint) | `73bb0ec21d53` |
| `CLICK-004` | `click.core.Parameter` | `0.255` | `True` (4 fail/0 err) | `True` (4+40) | `6/6` (`1.0`) | `True` (`0` lint) | `ff2afdf63b76` |
| `CLICK-005` | `click.core.Command` | `0.205` | `True` (4 fail/0 err) | `True` (4+40) | `3/3` (`1.0`) | `True` (`0` lint) | `dc876d91fabb` |

## Per-Mutant Execution Matrix
| Mutant ID | Target File | Line | Operator | Status | Killing Test |
|---|---|---:|---|---|---|
| `CLICK-001-M01` | `src/click/precedence.py` | 57 | `return_none` | **KILLED** | `test_click_001_feature.py::test_precedence_profile_inactive_and_singleton` |
| `CLICK-001-M02` | `src/click/precedence.py` | 30 | `return_none` | **KILLED** | `test_click_001_feature.py::test_precedence_profile_cli_override_and_ctx_meta` |
| `CLICK-001-M03` | `src/click/precedence.py` | 37 | `return_none` | **KILLED** | `test_click_001_feature.py::test_precedence_profile_inactive_and_singleton` |
| `CLICK-001-M04` | `src/click/precedence.py` | 36 | `return_none` | **KILLED** | `test_click_001_feature.py::test_precedence_profile_cli_override_and_ctx_meta` |
| `CLICK-001-M05` | `src/click/precedence.py` | 43 | `return_none` | **KILLED** | `test_click_001_feature.py::test_precedence_profile_cli_override_and_ctx_meta` |
| `CLICK-002-M01` | `src/click/presets.py` | 17 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M02` | `src/click/presets.py` | 93 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M03` | `src/click/presets.py` | 106 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M04` | `src/click/presets.py` | 45 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M05` | `src/click/presets.py` | 70 | `negate_bool` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M06` | `src/click/presets.py` | 73 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M07` | `src/click/presets.py` | 79 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-002-M08` | `src/click/presets.py` | 91 | `return_none` | **KILLED** | `test_click_002_feature.py::test_preset_decorator_and_multi_command_reuse` |
| `CLICK-003-M01` | `src/click/invocation.py` | 39 | `return_none` | **KILLED** | `test_click_003_feature.py::test_invocation_record_serialization_and_validation` |
| `CLICK-003-M02` | `src/click/invocation.py` | 32 | `invert_not_in` | **KILLED** | `test_click_003_feature.py::test_invocation_record_sources_cli_env_default` |
| `CLICK-003-M03` | `src/click/invocation.py` | 33 | `suppress_raise` | **KILLED** | `test_click_003_feature.py::test_invocation_record_serialization_and_validation` |
| `CLICK-004-M01` | `src/click/normalizers.py` | 11 | `return_none` | **KILLED** | `test_click_004_feature.py::test_option_normalizer_before_type_conversion` |
| `CLICK-004-M02` | `src/click/normalizers.py` | 16 | `return_none` | **KILLED** | `test_click_004_feature.py::test_option_normalizer_before_type_conversion` |
| `CLICK-004-M03` | `src/click/normalizers.py` | 21 | `return_none` | **KILLED** | `test_click_004_feature.py::test_normalizer_with_multiple_and_nargs` |
| `CLICK-004-M04` | `src/click/normalizers.py` | 31 | `return_none` | **KILLED** | `test_click_004_feature.py::test_argument_normalizer_and_slugify` |
| `CLICK-004-M05` | `src/click/normalizers.py` | 43 | `return_none` | **KILLED** | `test_click_004_feature.py::test_option_normalizer_before_type_conversion` |
| `CLICK-004-M06` | `src/click/normalizers.py` | 41 | `return_none` | **KILLED** | `test_click_004_feature.py::test_option_normalizer_before_type_conversion` |
| `CLICK-005-M01` | `src/click/hooks.py` | 17 | `return_none` | **KILLED** | `test_click_005_feature.py::test_command_hooks_isolated_between_commands` |
| `CLICK-005-M02` | `src/click/hooks.py` | 23 | `return_none` | **KILLED** | `test_click_005_feature.py::test_command_hooks_isolated_between_commands` |
| `CLICK-005-M03` | `src/click/hooks.py` | 27 | `return_none` | **KILLED** | `test_click_005_feature.py::test_command_hooks_isolated_between_commands` |
