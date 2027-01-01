"""Persistent cancellable jobs; workers reuse the existing core checkpoints."""

import copy
import json
import logging
import os
import threading
import time
import uuid

from ..app_logging import redact_sensitive
from ..errors import InstallPausedError, OperationCancelledError, ProjectError, classify_error
from ..platforms import portable_home
from ..power import keep_awake
from ..storage import atomic_write_text
from ..task_control import CancellationToken, cancellation_scope, check_cancelled
from .recovery import bind_recognition, failure_issues, technical_detail

ACTIVE = {"queued", "running", "cancelling"}
HISTORY = 50
logger = logging.getLogger(__name__)


class Tasks:
    def __init__(self, execute, path=None):
        self.execute = execute
        self.path = path or portable_home() / "runtime" / "tasks.json"
        self.lock = threading.RLock()
        self.tokens = {}
        self.version = 1
        self.items = self._load_initial_items()
        for task in self.items.values():
            if task["status"] in ACTIVE:
                task.update(
                    status="interrupted",
                    message="任务已中断；已完成的结果已保留。",
                    reference=None,
                )
                for plan in task.get("plans", {}).values():
                    if plan.get("status") == "running":
                        plan["status"] = "interrupted"
            elif task.get("reference") is not None:
                task["reference"] = None
        if self.items:
            self._prune()
            self._save()

    def _load_initial_items(self):
        if not self.path.is_file():
            return {}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if not isinstance(loaded, dict):
                raise ValueError("任务状态文件格式无效。")
            return loaded
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            backup = self.path.with_name(f"{self.path.name}.corrupt-{int(time.time())}")
            if backup.exists():
                backup = self.path.with_name(
                    f"{self.path.name}.corrupt-{int(time.time())}-{uuid.uuid4().hex[:6]}"
                )
            try:
                os.replace(self.path, backup)
                logger.warning("Corrupt tasks file backed up to %s: %s", backup, exc)
            except OSError as move_exc:
                logger.warning("Failed to back up corrupt tasks file %s: %s", self.path, move_exc)
            return {}

    def _prune(self):
        finished = sorted(
            (task for task in self.items.values() if task["status"] not in ACTIVE),
            key=lambda task: task.get("updated_at", 0),
        )
        for task in finished[:-HISTORY]:
            del self.items[task["id"]]

    def _save(self, *, best_effort: bool = False):
        self.version += 1
        try:
            atomic_write_text(self.path, json.dumps(self.items, ensure_ascii=False))
        except (OSError, ProjectError) as exc:
            if not best_effort:
                raise
            logger.warning("Transient failure saving %s: %s", self.path, exc)

    def list(self):
        with self.lock:
            return copy.deepcopy(list(self.items.values()))

    def poll(self, since=0):
        with self.lock:
            if since and int(since) == self.version:
                return {"changed": False, "version": self.version, "tasks": []}
            return {
                "changed": True,
                "version": self.version,
                "tasks": copy.deepcopy(list(self.items.values())),
            }

    def dismiss(self, identifier):
        with self.lock:
            task = self.items[identifier]
            if task["status"] in ACTIVE:
                raise ValueError("正在运行的任务不能隐藏。")
            task["hidden"] = True
            self._save()
            return {"hidden": True}

    def get(self, identifier):
        with self.lock:
            return copy.deepcopy(self.items[identifier])

    def assert_idle(self, resource):
        with self.lock:
            if any(
                t["resource"] == resource and t["status"] in ACTIVE for t in self.items.values()
            ):
                raise ValueError("这个项目或资源已有任务在运行。")

    def start(self, request, resource, identifier=None):
        with self.lock:
            self.assert_idle(resource)
            # Secrets are resolved in services, never put into task snapshots.
            if any("key" in name.lower() or "secret" in name.lower() for name in request):
                raise ValueError("任务里不能保存密钥。")
            identifier = identifier or uuid.uuid4().hex
            self.items[identifier] = {
                "id": identifier,
                "kind": request["kind"],
                "resource": resource,
                "status": "queued",
                "current": 0,
                "total": 0,
                "message": "",
                "logs": [],
                "result": None,
                "error": None,
                "error_code": None,
                "error_hint": None,
                "request": copy.deepcopy(request),
                "started_at": time.time(),
                "updated_at": time.time(),
                "reference": None,
                "plans": {},
            }
            token = self.tokens[identifier] = CancellationToken()
            self._prune()
            self._save()
            threading.Thread(
                target=self._run,
                args=(identifier, token),
                daemon=True,
                name=f"asmr-task-{identifier[:8]}",
            ).start()
            return self.get(identifier)

    def _run(self, identifier, token):
        last_save = 0.0

        def report(message="", current=0, total=0, **kwargs):
            nonlocal last_save
            if "desc" in kwargs:
                if isinstance(message, tuple):
                    current, total = message
                elif isinstance(message, (int, float)):
                    current, total = message, 1
                message = kwargs["desc"]
            with self.lock:
                task = self.items[identifier]
                message = redact_sensitive(message)
                task.update(message=message, current=current, total=total, updated_at=time.time())
                self.version += 1
                if message and (not task["logs"] or task["logs"][-1] != str(message)):
                    task["logs"] = [*task["logs"][-199:], str(message)]
                if time.monotonic() - last_save > 1.0:
                    self._save(best_effort=True)
                    last_save = time.monotonic()
            check_cancelled(token)

        def reference(payload):
            with self.lock:
                task = self.items[identifier]
                kind = payload.get("kind")
                if kind == "plan_stage" and task["kind"] != "batch":
                    # Every step counts from zero; the last step's figures say nothing about it.
                    # A queue counts its finished works instead.
                    task.update(current=0, total=0)
                if kind == "plan_stage":
                    # Which step of a work is running; keeps the reference prompt intact.
                    entry = task.setdefault("plans", {}).setdefault(payload["plan_id"], {})
                    seen = entry.setdefault("stages", [])
                    if payload["stage"] not in seen:
                        seen.append(payload["stage"])
                    entry["stage"] = payload["stage"]
                    entry["stage_at"] = time.time()
                elif kind == "queue":
                    task["plans"] = {
                        p["plan_id"]: {**p, "status": "queued"} for p in payload["plans"]
                    }
                elif kind in {"plan_started", "plan_finished"}:
                    entry = task.setdefault("plans", {}).setdefault(payload["plan_id"], {})
                    entry.update(
                        {
                            k: payload[k]
                            for k in ("work", "output", "error", "warnings", "log", "project_json")
                            if k in payload
                        }
                    )
                    if entry.get("error"):
                        entry["error"] = redact_sensitive(entry["error"])
                    entry["status"] = "running" if kind == "plan_started" else payload["status"]
                    task["reference"] = None
                else:
                    task["reference"] = dict(payload) if kind == "ready" else None
                self._save(best_effort=(kind == "plan_stage"))

        try:
            with self.lock:
                self.items[identifier]["status"] = "running"
                self._save()
                request = copy.deepcopy(self.items[identifier]["request"])
            with cancellation_scope(token), keep_awake():
                check_cancelled(token)
                result = self.execute(request, report, token, reference)
                check_cancelled(token)
            with self.lock:
                failure = result.get("error") if isinstance(result, dict) else None
                code, hint = classify_error(RuntimeError(str(failure))) if failure else (None, None)
                self.items[identifier].update(
                    status="failed" if failure else "completed",
                    error=redact_sensitive(failure) if failure else None,
                    error_code=result.get("error_code")
                    if isinstance(result, dict) and result.get("error_code")
                    else code,
                    error_hint=result.get("error_hint")
                    if isinstance(result, dict) and result.get("error_hint")
                    else hint,
                    result=result,
                    reference=None,
                )
                if not failure:
                    task = self.items[identifier]
                    task["current"] = task["total"] = task["total"] or 1
        except (OperationCancelledError, InstallPausedError) as exc:
            code, hint = classify_error(exc)
            with self.lock:
                self.items[identifier].update(
                    status="cancelled",
                    message=str(exc),
                    error_code=code,
                    error_hint=hint,
                    reference=None,
                )
        except Exception as exc:
            logger.exception("Task %s failed", identifier)
            code, hint = classify_error(exc)
            with self.lock:
                self.items[identifier].update(
                    status="failed",
                    error=redact_sensitive(exc),
                    error_code=code,
                    error_hint=hint,
                    reference=None,
                )
        finally:
            with self.lock:
                task = self.items[identifier]
                if task["status"] == "failed":
                    task["issues"] = failure_issues(
                        task, task["error"] or "", task["error_code"] or ""
                    )
                    if task["issues"] and task["error"]:
                        task["error"] = technical_detail(task["error"])
                task["updated_at"] = time.time()
                self.tokens.pop(identifier, None)
                self._save()

    def cancel(self, identifier):
        with self.lock:
            token = self.tokens.get(identifier)
            if token is None or self.items[identifier]["status"] not in ACTIVE:
                return self.get(identifier)
            self.items[identifier]["status"] = "cancelling"
            self._save()
        token.set()
        return self.get(identifier)

    def resume(self, identifier):
        task = self.get(identifier)
        if task["status"] not in {"cancelled", "interrupted", "failed"}:
            raise ValueError("这个任务不能继续。")
        request = task["request"]
        if request.get("project"):
            from ..models import load_project

            project, _ = load_project(request["project"])
            request["revision"] = project.revision
            if request["kind"] in {"analyze", "auto"}:
                bind_recognition(request, project.settings)
        return self.start(request, task["resource"], identifier)

    def close(self):
        for identifier in tuple(self.tokens):
            self.cancel(identifier)
