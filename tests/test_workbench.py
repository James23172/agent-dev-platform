import sys
import time
from types import SimpleNamespace

from fastapi.testclient import TestClient

from agent_dev.api import create_app
from agent_dev.config import RunConfig
from agent_dev.development import public_event, require_finished


def app_for(tmp_path, script='pass'):
    (tmp_path / 'auth').mkdir(exist_ok=True)
    return create_app(tmp_path / 'runs', lambda: RunConfig('test',
                      persistence_dir=str(tmp_path)), [sys.executable, '-c', script])


def finish(client, task_id):
    for _ in range(100):
        task = client.get('/api/tasks/' + task_id).json()
        if task['status'] in {'succeeded', 'failed', 'cancelled', 'timed_out', 'needs_review'}:
            return task
        time.sleep(.05)
    raise AssertionError('turn did not complete')


def test_empty_project_development_and_followup(tmp_path):
    script = "from pathlib import Path; Path('index.html').write_text('<h1>Hello</h1>')"
    with TestClient(app_for(tmp_path, script)) as client:
        project = client.post('/api/projects', json={'name': '空白网站'}).json()
        client.put(f"/api/projects/{project['id']}/acceptance", json={'mode': 'python'})
        assert client.get(f"/api/projects/{project['id']}/files").json() == []
        result = client.post(f"/api/projects/{project['id']}/messages", json={'text': '创建网站'})
        assert result.status_code == 202
        assert finish(client, result.json()['id'])['status'] == 'needs_review'
        base = f"/api/projects/{project['id']}"
        detail = client.get(base).json()
        assert detail['turns'][0]['prompt'] == '创建网站'
        assert client.get(base + '/file', params={'path': 'index.html'}).json()['content']
        changes = client.get(base + '/changes').json()
        assert changes[0]['path'] == 'index.html' and changes[0]['status'] == 'added'
        preview = client.get(base + '/preview/index.html')
        assert preview.status_code == 200
        assert 'sandbox' in preview.headers['content-security-policy']
        assert "connect-src 'none'" in preview.headers['content-security-policy']
        report = client.get('/api/tasks/' + result.json()['id'] + '/report').json()
        assert report['verification_status'] == 'inconclusive'
        again = client.post(base + '/messages', json={'text': '继续修改'})
        assert again.status_code == 202
        finish(client, again.json()['id'])
        assert len(client.get(base).json()['turns']) == 2
    with TestClient(app_for(tmp_path)) as client:
        assert len(client.get(base).json()['turns']) == 2


def test_project_validation_cancel_and_private_paths(tmp_path):
    with TestClient(app_for(tmp_path, 'import time; time.sleep(30)')) as client:
        assert client.post('/api/projects', json={'name': ''}).status_code == 422
        project = client.post('/api/projects', json={'name': 'Cancel'}).json()
        base = f"/api/projects/{project['id']}"
        assert client.post(base + '/messages', json={'text': ' '}).status_code == 422
        response = client.post(base + '/messages', json={'text': 'work'})
        assert response.status_code == 202
        assert client.post(base + '/messages', json={'text': 'again'}).status_code == 409
        task_id = response.json()['id']
        assert client.post('/api/tasks/' + task_id + '/cancel').status_code == 202
        assert finish(client, task_id)['status'] == 'cancelled'
        assert client.get(base + '/file', params={'path': '../project.json'}).status_code == 404
        assert client.get(base + '/preview/.env').status_code == 404


def test_public_events_exclude_reasoning_and_redact_secrets():
    event = SimpleNamespace(tool_name='terminal', thought='private reasoning',
                            action=SimpleNamespace(command='echo sk-abcdef123456'),
                            observation=None)
    data = public_event(event)
    assert 'private reasoning' not in str(data)
    assert 'sk-abcdef123456' not in str(data)
    assert '[REDACTED]' in data['command']


def test_sdk_iteration_limit_is_not_completed_execution():
    import pytest

    require_finished(SimpleNamespace(execution_status='finished'))
    for status in ('paused', 'error', 'stuck', 'waiting_for_confirmation'):
        with pytest.raises(RuntimeError, match='did not finish'):
            require_finished(SimpleNamespace(execution_status=status))
