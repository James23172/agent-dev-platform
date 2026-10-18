import sys
import time

import pytest
from fastapi.testclient import TestClient
from filelock import Timeout

from agent_dev.acceptance import AcceptancePolicy
from agent_dev.api import create_app
from agent_dev.config import ConfigurationError, RunConfig
from agent_dev.tasks import create_task, write_json


def setup_app(tmp_path, script='pass', provider=None):
    (tmp_path / 'auth').mkdir(exist_ok=True)
    config = provider or (lambda: RunConfig('test', persistence_dir=str(tmp_path)))
    return create_app(tmp_path / 'runs', config, [sys.executable, '-c', script])


def finish(client, task_id):
    for _ in range(100):
        task = client.get('/api/tasks/' + task_id).json()
        if task['status'] in {'succeeded', 'failed', 'cancelled', 'timed_out', 'needs_review'}:
            return task
        time.sleep(.05)
    pytest.fail('background task not finished')


def test_exercise_removed_and_origin_validation(tmp_path):
    with TestClient(setup_app(tmp_path)) as client:
        assert client.get('/practice').status_code == 404
        assert client.post('/api/tasks', json={'task_name': 'shopping-repair'}).status_code == 405
        assert '练习与验收' not in client.get('/').text
        assert client.post('/api/projects', json={'name': 'X'},
                           headers={'Origin': 'https://example.com'}).status_code == 403
        assert client.get('/api/tasks/not-uuid').status_code == 404
        assert client.post('/api/shutdown').status_code == 403


def test_manual_acceptance_without_model_and_policy_is_external(tmp_path):
    def unavailable():
        raise ConfigurationError('credential must not appear')

    app = setup_app(tmp_path, provider=unavailable)
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'Verify'}).json()
        base = '/api/projects/' + project['id']
        policy = {'mode': 'python', 'steps': []}
        assert client.put(base + '/acceptance', json=policy).status_code == 200
        response = client.post(base + '/messages', json={'text': 'work'})
        assert response.status_code == 503 and 'credential' not in response.text
        result = client.post(base + '/verify')
        assert result.status_code == 202
        assert finish(client, result.json()['id'])['status'] == 'needs_review'
        report = client.get('/api/tasks/' + result.json()['id'] + '/report').json()
        assert report['acceptance']['reason'] == 'no_tests'
        assert 'acceptance-policy.json' not in client.get(base + '/files').json()


def test_busy_policy_and_shutdown_cancel(tmp_path):
    app = setup_app(tmp_path, 'import time; time.sleep(20)')
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'Busy'}).json()
        base = '/api/projects/' + project['id']
        result = client.post(base + '/messages', json={'text': 'work'})
        task_id = result.json()['id']
        assert client.put(base + '/acceptance', json={'mode': 'auto'}).status_code == 409
        assert client.post(base + '/verify').status_code == 409
    with TestClient(setup_app(tmp_path)) as client:
        assert client.get('/api/tasks/' + task_id).json()['status'] == 'cancelled'


def test_interrupted_recovery_lock_and_legacy_hidden(tmp_path):
    root = tmp_path / 'runs'
    task = create_task(root, 'development')
    write_json(task.run_dir / 'submitted-by-web.json', {'version': 1})
    old = create_task(root, 'retired-preset')
    app = setup_app(tmp_path)
    published = []
    app.state.on_started = lambda: published.append('owner')
    with TestClient(app) as client:
        assert client.get('/api/tasks/' + task.id).json()['reason'] == 'server_interrupted'
        assert client.get('/api/tasks/' + old.id).status_code == 404
        rejected = setup_app(tmp_path)
        rejected.state.on_started = lambda: published.append('rejected')
        with pytest.raises(Timeout), TestClient(rejected):
            pass
        assert published == ['owner']


def test_frozen_policy_survives_worker_attempt_to_replace_workspace_rules(tmp_path):
    script = "from pathlib import Path; Path('acceptance-policy.json').write_text('{}')"
    app = setup_app(tmp_path, script)
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'Rules'}).json()
        base = '/api/projects/' + project['id']
        policy = AcceptancePolicy(mode='python').model_dump()
        client.put(base + '/acceptance', json=policy)
        result = client.post(base + '/messages', json={'text': 'try modifying workspace rules'})
        assert finish(client, result.json()['id'])['status'] == 'needs_review'
        assert client.get(base + '/acceptance').json() == policy


def test_automatic_python_pass_then_existing_test_tampering_fails(tmp_path):
    source = 'import unittest\nclass T(unittest.TestCase):\n def test_ok(self): self.assertTrue(True)\n'
    script = f"from pathlib import Path; Path('test_app.py').write_text({source!r})"
    app = setup_app(tmp_path, script)
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'Python'}).json()
        base = '/api/projects/' + project['id']
        response = client.post(base + '/messages', json={'text': 'write code'})
        task_id = response.json()['id']
        assert finish(client, task_id)['status'] == 'succeeded'
        report = client.get('/api/tasks/' + task_id + '/report').json()
        assert report['verification_status'] == 'passed'
        assert report['acceptance']['tests_run'] == 1
        app.state.service.worker_command = [sys.executable, '-c',
            "from pathlib import Path; Path('test_app.py').write_text('# removed')"]
        response = client.post(base + '/messages', json={'text': 'tamper'})
        assert finish(client, response.json()['id'])['reason'] == 'existing_tests_changed'


def test_cancel_during_independent_verification(tmp_path):
    source = 'import time\ntime.sleep(20)\n'
    script = f"from pathlib import Path; Path('test_slow.py').write_text({source!r})"
    app = setup_app(tmp_path, script)
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'Cancel verification'}).json()
        response = client.post('/api/projects/' + project['id'] + '/messages',
                               json={'text': 'work'})
        task_id = response.json()['id']
        for _ in range(100):
            if client.get('/api/tasks/' + task_id).json()['status'] == 'verifying':
                break
            time.sleep(.02)
        else:
            pytest.fail('verification did not start')
        client.post('/api/tasks/' + task_id + '/cancel')
        assert finish(client, task_id)['status'] == 'cancelled'
        assert client.get('/api/tasks/' + task_id + '/report').json()[
            'acceptance']['status'] == 'cancelled'


def test_worker_failure_does_not_claim_acceptance_passed(tmp_path):
    app = setup_app(tmp_path, 'raise SystemExit(7)')
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'Failure'}).json()
        response = client.post('/api/projects/' + project['id'] + '/messages',
                               json={'text': 'work'})
        task_id = response.json()['id']
        assert finish(client, task_id)['reason'] == 'worker_failed'
        report = client.get('/api/tasks/' + task_id + '/report').json()
        assert report['verification_status'] == 'not_run'


def test_failure_state_is_not_published_before_complete_report(tmp_path, monkeypatch):
    from threading import Event

    from agent_dev import development

    blocked, release = Event(), Event()
    actual_write = development.write_json

    def pause_report(path, data):
        if path.name == 'report.json':
            blocked.set()
            assert release.wait(5)
        actual_write(path, data)

    monkeypatch.setattr(development, 'write_json', pause_report)
    with TestClient(setup_app(tmp_path, 'raise SystemExit(7)')) as client:
        project = client.post('/api/projects', json={'name': 'Publication order'}).json()
        task_id = client.post('/api/projects/' + project['id'] + '/messages',
                              json={'text': 'work'}).json()['id']
        try:
            assert blocked.wait(5)
            assert client.get('/api/tasks/' + task_id).json()['status'] == 'running'
        finally:
            release.set()
        assert finish(client, task_id)['status'] == 'failed'
        assert client.get('/api/tasks/' + task_id + '/report').json()[
            'verification_status'] == 'not_run'


def test_manual_reruns_do_not_displace_development_context(tmp_path, monkeypatch):
    app = setup_app(tmp_path)
    with TestClient(app) as client:
        project = client.post('/api/projects', json={'name': 'History'}).json()
        base = '/api/projects/' + project['id']
        first = client.post(base + '/messages', json={'text': '记住真正的开发需求'}).json()
        finish(client, first['id'])
        for _ in range(7):
            task = client.post(base + '/verify').json()
            finish(client, task['id'])
        captured = []

        def capture(record, config, store, project_id, prompt, history, *args):
            from agent_dev.tasks import transition

            captured.extend(history)
            transition(record, 'running')
            transition(record, 'verifying')
            transition(record, 'needs_review')

        monkeypatch.setattr('agent_dev.service.execute_development', capture)
        second = client.post(base + '/messages', json={'text': '继续开发'}).json()
        finish(client, second['id'])
        assert {'role': 'user', 'content': '记住真正的开发需求'} in captured
        assert not any(item['content'] == '平台独立验收当前项目' for item in captured)
