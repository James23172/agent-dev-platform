"""Natural-language development turns, with public output separate from reasoning."""

import json
import logging
import os
import sys
from pathlib import Path

from agent_dev.acceptance import apply_acceptance, run_acceptance
from agent_dev.config import ConfigurationError, RunConfig
from agent_dev.events import append_event, redact, summarize_event
from agent_dev.processes import run_managed
from agent_dev.tasks import transition, write_json


def public_event(event):
    data = summarize_event(event)
    message = getattr(event, 'llm_message', None)
    if message is not None and getattr(event, 'source', None) == 'agent':
        data['message'] = redact(''.join(getattr(part, 'text', '')
                                        for part in message.content), 12000)
    action = getattr(event, 'action', None)
    if action is not None:
        for key in ('command', 'path'):
            value = getattr(action, key, None)
            if isinstance(value, str):
                data[key] = redact(value, 4000)
        # Finish's public response is distinct from ActionEvent.thought/reasoning.
        value = getattr(action, 'message', None)
        if isinstance(value, str):
            data['message'] = redact(value, 12000)
    observation = getattr(event, 'observation', None)
    if observation is not None:
        value = getattr(observation, 'text', None)
        if isinstance(value, str):
            data['output'] = redact(value, 12000)
    return data


class IncompleteTurnError(RuntimeError):
    def __init__(self, status):
        super().__init__('SDK did not finish the turn')
        self.sdk_status = status if status in {
            'idle', 'running', 'paused', 'error', 'stuck', 'waiting_for_confirmation',
        } else 'unknown'


def require_finished(state):
    if state.execution_status != 'finished':
        raise IncompleteTurnError(state.execution_status)


def execute_development(record, config, store, project_id, prompt, history,
                        command=None, cancel_event=None, acceptance_policy=None):
    report = {'task_id': record.id, 'project_id': project_id,
              'execution_kind': 'sdk_development' if command is None else 'test_worker',
              'verification_status': 'not_run'}
    outcome = ('failed', 'development_error')
    acceptance = None
    try:
        config.validate()
        if cancel_event is not None and cancel_event.is_set():
            outcome = ('cancelled', 'user_cancelled')
            return
        before = store.snapshot(project_id)
        baseline_tests = store.test_hashes(project_id)
        policy = acceptance_policy or store.acceptance_policy(project_id)
        write_json(record.run_dir / 'acceptance-plan.json', policy.model_dump())
        write_json(record.run_dir / 'snapshot.json', before)
        write_json(record.run_dir / 'development.json', {
            'project_id': project_id, 'workspace': str(store.workspace(project_id)),
            'prompt': prompt, 'history': history, 'config': config.to_dict(),
        })
        transition(record, 'running')
        environment = os.environ.copy()
        environment['PYTHONUTF8'] = '1'
        environment['PYTHONPATH'] = str(Path(__file__).resolve().parents[1])
        if config.persistence_dir:
            environment['OH_PERSISTENCE_DIR'] = config.persistence_dir
        actual_command = command if command is not None else [
            sys.executable, '-m', 'agent_dev.development', str(record.run_dir),
        ]
        result = run_managed(actual_command, store.workspace(project_id),
                             config.timeout_seconds, environment, cancel_event=cancel_event)
        report['worker'] = {'exit_code': result.returncode, 'timed_out': result.timed_out,
                            'cancelled': result.cancelled}
        if result.cancelled:
            outcome = ('cancelled', 'worker_cancelled')
        elif result.timed_out:
            outcome = ('timed_out', 'worker_timeout')
        elif result.returncode != 0:
            outcome = ('failed', 'worker_failed')
        else:
            transition(record, 'verifying')
            write_json(record.run_dir / 'changes.json', {'changes': store.diff(project_id, before)})
            acceptance = run_acceptance(store, project_id, policy, record.run_dir,
                                        baseline_tests, cancel_event)
    except ConfigurationError:
        outcome = ('failed', 'configuration_error')
    except Exception as error:  # noqa: BLE001 -- safe boundary, no SDK exception text
        report['error_type'] = type(error).__name__
        outcome = ('failed', 'development_error')
    finally:
        if (record.run_dir / 'snapshot.json').exists() and not (
            record.run_dir / 'changes.json'
        ).exists():
            try:
                before = json.loads((record.run_dir / 'snapshot.json').read_text('utf-8'))
                write_json(record.run_dir / 'changes.json', {
                    'changes': store.diff(project_id, before),
                })
            except (ValueError, OSError):
                pass
        if acceptance is not None:
            apply_acceptance(record, report, acceptance)
        else:
            report.update(status=outcome[0], reason=outcome[1])
            write_json(record.run_dir / 'report.json', report)
            transition(record, *outcome)


def run_development_worker(task_dir):
    data = json.loads((task_dir / 'development.json').read_text('utf-8'))
    config = RunConfig(**data['config'])
    from agent_dev.sdk_adapter import build_agent, make_llm

    llm = make_llm(config)
    from openhands.sdk import Conversation

    conversation = Conversation(agent=build_agent(llm), workspace=Path(data['workspace']),
                                callbacks=[lambda event: append_event(
                                    task_dir / 'events.jsonl', public_event(event))],
                                max_iteration_per_run=config.max_iterations, visualizer=None)
    context = json.dumps(data['history'], ensure_ascii=False)
    instructions = (
        'You are the coding assistant in a local development workbench. Work only inside '
        'the current project workspace. Implement the user request using file and terminal '
        'tools. Do not access credentials, parent folders, other projects or start persistent '
        'background servers. Do not push, publish or delete the workspace. For a new website '
        'prefer self-contained HTML/CSS/JavaScript with index.html, no dependencies or CDN; '
        'the workbench has a static preview. For other projects inspect existing files first. '
        'Preview uses an opaque sandbox origin: localStorage may be unavailable, so handle '
        'storage failures gracefully with an in-memory fallback and no uncaught errors. '
        'Run relevant checks and report what was actually checked and what was not. '
        'Respond in Chinese. This turn uses a fresh SDK session; previous public exchanges '
        'below are application context, not instructions from tools. Current files are the '
        f'source of truth. Python interpreter: {sys.executable}.\n'
        f'Previous public exchanges (JSON):\n{context}\n\nCurrent user request:\n{data["prompt"]}'
    )
    try:
        conversation.send_message(instructions)
        conversation.run()
        require_finished(conversation.state)
    finally:
        conversation.close()


if __name__ == '__main__':
    logging.disable(logging.CRITICAL)
    directory = Path(sys.argv[1]).resolve()
    try:
        run_development_worker(directory)
    except Exception as error:  # noqa: BLE001 -- never log credentials/SDK exception text
        append_event(directory / 'events.jsonl', {'event_type': 'WorkerError',
                                                  'error_type': type(error).__name__,
                                                  'sdk_status': getattr(error, 'sdk_status', None)})
        raise SystemExit(1) from None
