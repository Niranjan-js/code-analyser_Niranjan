"""
task_validator.py
=================
Strict validation for TaskSpec objects:
  - Required non-empty fields
  - Valid 40-char hexadecimal base_commit SHA
  - Distinct feature_area across all tasks
  - Distinct extension_point across all tasks
  - Non-empty fail_to_pass_tests and acceptance_criteria
"""

from __future__ import annotations

from taskforge.task_generation.task_spec import TaskSpec


class TaskValidationError(Exception):
    pass


class TaskValidator:
    """Validates generated TaskSpec collections for completeness and distinctness."""

    def validate_all(self, tasks: list[TaskSpec], expected_count: int | None = None) -> None:
        if len(tasks) < 1:
            raise TaskValidationError("At least one task must be generated.")
        if expected_count is not None and len(tasks) != expected_count:
            raise TaskValidationError(
                f"Expected {expected_count} tasks, got {len(tasks)}."
            )

        seen_ids: set[str] = set()
        seen_areas: set[str] = set()
        seen_ext_points: set[str] = set()

        for task in tasks:
            self._validate_single(task)
            if task.task_id in seen_ids:
                raise TaskValidationError(f"Duplicate task_id '{task.task_id}'")
            seen_ids.add(task.task_id)

            if task.feature_area in seen_areas:
                raise TaskValidationError(
                    f"Duplicate feature_area '{task.feature_area}' in {task.task_id}"
                )
            seen_areas.add(task.feature_area)

            if task.extension_point in seen_ext_points:
                raise TaskValidationError(
                    f"Duplicate extension_point '{task.extension_point}' in {task.task_id}"
                )
            seen_ext_points.add(task.extension_point)

    def _validate_single(self, task: TaskSpec) -> None:
        if not task.task_id or "-" not in task.task_id:
            raise TaskValidationError(f"Invalid task_id: {task.task_id!r}")

        if not task.title or len(task.title.strip()) < 5:
            raise TaskValidationError(f"{task.task_id}: title too short")

        if not task.description or len(task.description.strip()) < 50:
            raise TaskValidationError(f"{task.task_id}: description too short")

        if len(task.base_commit) != 40 or not all(
            c in "0123456789abcdef" for c in task.base_commit.lower()
        ):
            raise TaskValidationError(
                f"{task.task_id}: base_commit must be a 40-char hex SHA, got {task.base_commit!r}"
            )

        if task.difficulty not in {"easy", "medium", "hard"}:
            raise TaskValidationError(
                f"{task.task_id}: invalid difficulty {task.difficulty!r}"
            )

        if not task.fail_to_pass_tests:
            raise TaskValidationError(
                f"{task.task_id}: must have at least one fail_to_pass test"
            )

        if not task.acceptance_criteria:
            raise TaskValidationError(
                f"{task.task_id}: must have acceptance criteria"
            )
