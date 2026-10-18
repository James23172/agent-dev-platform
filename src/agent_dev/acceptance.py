"""Independent acceptance with explicit coverage, frozen rules and bounded processes."""

import json
import os
import shutil
import time
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from agent_dev.events import redact
from agent_dev.processes import run_managed
from agent_dev.tasks import now, write_json
from agent_dev.verification import verify_workspace


class BrowserStep(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    action: Literal['click', 'text', 'fill']
    text: str = Field(min_length=1, max_length=200)
    value: str = Field(default='', max_length=1000)


class AcceptancePolicy(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Literal['auto', 'browser', 'python'] = 'auto'
    steps: list[BrowserStep] = Field(default_factory=list, max_length=30)

    @model_validator(mode='after')
    def browser_rules_need_browser(self):
        if self.mode == 'python' and self.steps:
            raise ValueError('Browser rules cannot be used in Python-only mode')
        return self


def run_acceptance(store, project_id, policy, output_dir, baseline_tests=None,
                   cancel_event=None, timeout_seconds=45):
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    result = {'status': 'inconclusive', 'coverage': 'none', 'checks': [], 'tests_run': 0,
              'started_at': now()}

    def finish(status, reason, **extra):
        result.update(status=status, reason=reason, **extra)
        result.update(finished_at=now(), duration_seconds=round(time.monotonic() - started, 3))
        write_json(output_dir / 'acceptance.json', result)
        return result

    if cancel_event is not None and cancel_event.is_set():
        return finish('cancelled', 'acceptance_cancelled')
    hashes = store.test_hashes(project_id)
    if baseline_tests is not None and any(hashes.get(k) != v for k, v in baseline_tests.items()):
        return finish('failed', 'existing_tests_changed', checks=[{
            'name': '已有测试保持不变', 'status': 'failed', 'detail': '已有测试被修改或删除',
        }])
    files = store.files(project_id)
    mode = policy.mode
    if mode == 'auto':
        mode = 'browser' if policy.steps or 'index.html' in files else 'python' if any(
            name.endswith('.py') for name in files) else 'unsupported'
    result['mode'] = mode
    write_json(output_dir / 'acceptance-plan.json', policy.model_dump())
    checked_workspace = output_dir / 'checked-workspace'
    checked_workspace.mkdir(exist_ok=True)
    for name in files:
        destination = checked_workspace / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(store.path(project_id, name), destination)
    if mode == 'python':
        result['coverage'] = 'project_tests'
        check = verify_workspace(checked_workspace, timeout_seconds=timeout_seconds,
                                 cancel_event=cancel_event)
        result.update(tests_run=check.tests_run, failures=check.failures, errors=check.errors,
                      skipped=check.skipped, exit_code=check.exit_code)
        result['checks'] = [{'name': 'Python unittest 独立运行',
                             'status': 'passed' if check.passed else 'failed',
                             'detail': check.output_summary}]
        if check.cancelled:
            return finish('cancelled', 'acceptance_cancelled')
        if check.timed_out:
            return finish('timed_out', 'acceptance_timeout')
        if check.tests_run == 0 and not check.errors:
            return finish('inconclusive', 'no_tests')
        return finish('passed' if check.passed else 'failed',
                      'project_tests_passed' if check.passed else 'project_tests_failed')
    if mode != 'browser':
        return finish('inconclusive', 'unsupported_project')
    result['coverage'] = 'functional' if policy.steps else 'smoke'
    if 'index.html' not in files:
        return finish('inconclusive', 'missing_index_html')
    node = shutil.which('node')
    if not node:
        return finish('inconclusive', 'browser_runtime_unavailable')
    request_path = output_dir / 'browser-request.json'
    response_path = output_dir / 'browser-result.json'
    write_json(request_path, {'workspace': str(checked_workspace.resolve()), 'files': files,
                              'steps': [step.model_dump() for step in policy.steps]})
    environment = os.environ.copy()
    environment['NODE_PATH'] = str(Path.cwd() / 'node_modules')
    command = [node, str(Path(__file__).with_name('browser_acceptance.cjs')),
               str(request_path.resolve()), str(response_path.resolve())]
    completed = run_managed(command, store.workspace(project_id), timeout_seconds,
                            environment, cancel_event=cancel_event)
    if completed.cancelled:
        return finish('cancelled', 'acceptance_cancelled')
    if completed.timed_out:
        return finish('timed_out', 'acceptance_timeout')
    if completed.returncode != 0 or not response_path.is_file():
        return finish('inconclusive', 'browser_runtime_unavailable')
    try:
        data = json.loads(response_path.read_text('utf-8'))
        if data.get('status') not in {'passed', 'failed', 'inconclusive'}:
            raise ValueError
        checks = data['checks']
        if not isinstance(checks, list) or len(checks) > 40:
            raise ValueError
        if data['status'] == 'passed' and (len(checks) < 2 + len(policy.steps)
                or any(check.get('status') != 'passed' for check in checks)):
            raise ValueError
        result['checks'] = [{key: redact(str(check.get(key, '')), 2000)
                              for key in ('name', 'status', 'detail')} for check in checks]
        return finish(data['status'], data.get('reason', 'browser_checked'),
                      tests_run=len(checks))
    except (ValueError, KeyError, TypeError):
        return finish('inconclusive', 'invalid_browser_result')


def apply_acceptance(record, report, acceptance):
    """Persist report before exposing terminal task state to polling clients."""
    from agent_dev.tasks import transition

    report['acceptance'] = acceptance
    report['verification_status'] = acceptance['status']
    target = {'passed': 'succeeded', 'failed': 'failed', 'cancelled': 'cancelled',
              'timed_out': 'timed_out', 'inconclusive': 'needs_review'}[acceptance['status']]
    report.update(status=target, reason=acceptance['reason'])
    write_json(record.run_dir / 'report.json', report)
    transition(record, target, acceptance['reason'])
