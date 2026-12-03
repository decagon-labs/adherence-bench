"""Load one scenario's task.json."""
import json
from pathlib import Path

from adherence_bench.catalog import DataTask


def load_task_dir(path) -> DataTask:
    path = Path(path)
    task = json.loads((path / "task.json").read_text(encoding="utf-8"))
    return DataTask(task["id"], task.get("title", task["id"]), task.get("company"), task, path)
