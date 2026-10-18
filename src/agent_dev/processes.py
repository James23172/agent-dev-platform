"""Bounded subprocesses with cleanup of task-owned process trees."""

import os
import signal
import subprocess
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path
from threading import Event


@dataclass
class ProcessResult:
    returncode: int | None
    timed_out: bool = False
    cancelled: bool = False
    stdout_tail: str = ""
    stderr_tail: str = ""


def run_managed(
    command: list[str], cwd: Path, timeout_seconds: float,
    env: dict[str, str] | None = None,
    cancel_event: Event | None = None,
) -> ProcessResult:
    if timeout_seconds <= 0:
        raise ValueError("timeout must be positive")
    options = {"start_new_session": True} if os.name != "nt" else {
        "creationflags": subprocess.CREATE_NEW_PROCESS_GROUP,
    }
    with tempfile.TemporaryFile() as stdout, tempfile.TemporaryFile() as stderr:
        process = subprocess.Popen(command, cwd=cwd, env=env, stdout=stdout, stderr=stderr,
                                   stdin=subprocess.DEVNULL, **options)
        job = None
        assigned = False
        try:
            if os.name == "nt":
                import win32api
                import win32job

                job = win32job.CreateJobObject(None, "")
                info = win32job.QueryInformationJobObject(
                    job, win32job.JobObjectExtendedLimitInformation
                )
                info["BasicLimitInformation"]["LimitFlags"] = (
                    win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
                )
                win32job.SetInformationJobObject(
                    job, win32job.JobObjectExtendedLimitInformation, info
                )
                win32job.AssignProcessToJobObject(job, int(process._handle))
                assigned = True
            result = ProcessResult(None)
            try:
                if cancel_event is None:
                    result.returncode = process.wait(timeout=timeout_seconds)
                else:
                    deadline = time.monotonic() + timeout_seconds
                    while True:
                        if cancel_event.is_set():
                            result.cancelled = True
                            break
                        remaining = deadline - time.monotonic()
                        if remaining <= 0:
                            result.timed_out = True
                            break
                        try:
                            result.returncode = process.wait(timeout=min(0.1, remaining))
                            break
                        except subprocess.TimeoutExpired:
                            continue
            except subprocess.TimeoutExpired:
                result.timed_out = True
            except KeyboardInterrupt:
                result.cancelled = True
        finally:
            if job is not None:
                win32api.CloseHandle(job)
            if os.name != "nt":
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
            elif not assigned and process.poll() is None:
                subprocess.run(
                    ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                    capture_output=True, timeout=10, check=False,
                )
            if process.poll() is None:
                process.kill()
            process.wait(timeout=10)
        for stream, field in ((stdout, "stdout_tail"), (stderr, "stderr_tail")):
            stream.seek(0, os.SEEK_END)
            stream.seek(max(0, stream.tell() - 8000))
            setattr(result, field, stream.read().decode("utf-8", errors="replace"))
        return result
