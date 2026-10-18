"""Single-owner local task service; durable records, bounded concurrency."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event, Lock
from uuid import UUID

from filelock import FileLock

from agent_dev.development import execute_development
from agent_dev.events import redact
from agent_dev.projects import ProjectStore
from agent_dev.runner import execute_task, fixture_path
from agent_dev.tasks import TaskRecord, create_task, transition, write_json


class BusyError(Exception):
    pass


class TaskService:
    def __init__(self, root, config_provider, worker_command=None):
        self.root = Path(root).resolve()
        self.root.mkdir(parents=True, exist_ok=True)
        self.file_lock = FileLock(self.root / '.web.lock')
        self.file_lock.acquire(timeout=0)
        self.config_provider = config_provider
        self.worker_command = worker_command
        self.lock = Lock()
        self.active = None
        self.cancel_event = None
        self.closed = False
        self.executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix='agent-task')
        self.projects = ProjectStore(self.root.parent / 'projects')
        try:
            for task in self.list_tasks():
                directory = self.directory(task['id'])
                if (directory / 'submitted-by-web.json').exists() and task['status'] in {
                    'created', 'running', 'verifying',
                }:
                    data = json.loads((directory / 'task.json').read_text(encoding='utf-8'))
                    data['run_dir'] = directory
                    record = TaskRecord(**data)
                    transition(record, 'failed', 'server_interrupted')
                    write_json(directory / 'report.json', {
                        'task_id': record.id, 'status': 'failed', 'reason': 'server_interrupted',
                    })
        except BaseException:
            self.close()
            raise

    def directory(self, task_id):
        try:
            if str(UUID(task_id)) != task_id:
                raise ValueError
        except (ValueError, AttributeError):
            raise FileNotFoundError from None
        directory = self.root / task_id
        if directory.is_symlink() or not directory.is_dir():
            raise FileNotFoundError
        return directory

    def get_task(self, task_id):
        data = json.loads((self.directory(task_id) / 'task.json').read_text(encoding='utf-8'))
        result = {key: data[key] for key in (
            'id', 'task_name', 'status', 'created_at', 'updated_at', 'reason',
        )}
        turn_path = self.directory(task_id) / 'turn.json'
        if turn_path.exists():
            turn = json.loads(turn_path.read_text('utf-8'))
            result.update(project_id=turn['project_id'], prompt=turn['prompt'])
        return result

    def list_tasks(self):
        records = []
        for directory in self.root.iterdir():
            try:
                records.append(self.get_task(directory.name))
            except (FileNotFoundError, ValueError, KeyError):
                continue
        return sorted(records, key=lambda task: task['created_at'], reverse=True)

    def submit(self):
        with self.lock:
            if self.closed or self.active is not None:
                raise BusyError
            config = self.config_provider()
            config.validate()
            record = create_task(self.root, 'shopping-repair')
            write_json(record.run_dir / 'submitted-by-web.json', {'version': 1})
            snapshot = self.get_task(record.id)
            self.active = record.id
            self.cancel_event = Event()
            self.executor.submit(self._run, record, config, self.cancel_event)
            return snapshot

    def _run(self, record, config, cancel):
        try:
            execute_task(record, config, self.worker_command, cancel)
        finally:
            with self.lock:
                self.active = None
                self.cancel_event = None

    def project_detail(self, project_id):
        project = self.projects.get(project_id)
        turns = [task for task in reversed(self.list_tasks())
                 if task.get('project_id') == project_id]
        for task in turns:
            task['events'] = self.events(task['id'])
            task['report'] = self.report(task['id'])
        return {**project, 'turns': turns}

    def submit_development(self, project_id, prompt):
        self.projects.get(project_id)
        with self.lock:
            if self.closed or self.active is not None:
                raise BusyError
            config = self.config_provider()
            config.validate()
            history = []
            for turn in self.project_detail(project_id)['turns'][-6:]:
                history.append({'role': 'user', 'content': turn['prompt']})
                replies = [event['message'] for event in turn['events'] if event.get('message')]
                if replies:
                    history.append({'role': 'assistant', 'content': replies[-1][:4000]})
            prompt = redact(prompt, 6000)
            record = create_task(self.root, 'development')
            write_json(record.run_dir / 'turn.json', {'project_id': project_id, 'prompt': prompt})
            write_json(record.run_dir / 'submitted-by-web.json', {'version': 1})
            snapshot = self.get_task(record.id)
            self.active = record.id
            self.cancel_event = Event()
            self.executor.submit(self._run_development, record, config, self.cancel_event,
                                 project_id, prompt, history)
            return snapshot

    def _run_development(self, record, config, cancel, project_id, prompt, history):
        try:
            execute_development(record, config, self.projects, project_id, prompt, history,
                                self.worker_command, cancel)
        finally:
            with self.lock:
                self.active = None
                self.cancel_event = None

    def changes(self, project_id):
        self.projects.get(project_id)
        for task in self.list_tasks():
            if task.get('project_id') == project_id:
                path = self.directory(task['id']) / 'snapshot.json'
                if path.exists():
                    before = json.loads(path.read_text('utf-8'))
                    return self.projects.diff(project_id, before)
        return []

    def cancel(self, task_id):
        self.get_task(task_id)
        with self.lock:
            if self.active != task_id:
                raise BusyError
            self.cancel_event.set()

    def report(self, task_id):
        path = self.directory(task_id) / 'report.json'
        if not path.exists():
            return {'task_id': task_id, 'status': self.get_task(task_id)['status']}
        data = json.loads(path.read_text(encoding='utf-8'))
        return {key: value for key, value in data.items() if key in {
            'task_id', 'status', 'reason', 'execution_kind', 'before', 'after',
            'fixed_tests_unchanged', 'worker', 'error_type',
            'project_id', 'verification_status',
        }}

    def events(self, task_id):
        path = self.directory(task_id) / 'events.jsonl'
        if not path.exists():
            return []
        events = []
        for line in path.read_text(encoding='utf-8').splitlines()[-200:]:
            try:
                data = json.loads(line)
                events.append({k: v for k, v in data.items() if k in {
                    'event_type', 'id', 'tool_name', 'tool_call_id', 'action_id', 'exit_code',
                    'error_type',
                    'command', 'path', 'message', 'output',
                    'sdk_status',
                }})
            except ValueError:
                continue
        return events

    def code(self, task_id):
        directory = self.directory(task_id)
        path = directory / 'workspace' / 'cart.py'
        current = ''
        if path.exists() and path.resolve().is_relative_to(directory) and path.stat().st_size < 65536:
            current = path.read_text(encoding='utf-8-sig')
        return {'original': (fixture_path() / 'cart.py').read_text(encoding='utf-8'),
                'current': current}

    def close(self):
        with self.lock:
            self.closed = True
            if self.cancel_event is not None:
                self.cancel_event.set()
        self.executor.shutdown(wait=True)
        self.file_lock.release()
