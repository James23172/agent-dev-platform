import sys
import time

import pytest
from fastapi.testclient import TestClient
from filelock import Timeout

from agent_dev.api import create_app
from agent_dev.config import RunConfig
from agent_dev.tasks import create_task, write_json


@pytest.fixture
def setup(tmp_path):
    (tmp_path / 'auth').mkdir()
    return tmp_path / 'runs', lambda: RunConfig('test', persistence_dir=str(tmp_path))


def wait_terminal(client, task_id):
    for _ in range(100):
        task = client.get('/api/tasks/' + task_id).json()
        if task['status'] in {'succeeded', 'failed', 'cancelled', 'timed_out'}:
            return task
        time.sleep(.1)
    pytest.fail('task did not finish')


def test_submit_busy_cancel_and_history(setup):
    root, config = setup
    command = [sys.executable, '-c', 'import time; time.sleep(30)']
    with TestClient(create_app(root, config, command)) as client:
        assert client.get('/').status_code == 200
        assert client.get('/health').json()['configuration_ready']
        response = client.post('/api/tasks', json={'task_name': 'shopping-repair'})
        assert response.status_code == 202
        task_id = response.json()['id']
        assert 'run_dir' not in response.json()
        assert client.post('/api/tasks', json={'task_name': 'shopping-repair'}).status_code == 409
        assert client.post('/api/tasks/' + task_id + '/cancel').status_code == 202
        assert wait_terminal(client, task_id)['status'] == 'cancelled'
        assert client.get('/api/tasks/' + task_id + '/report').json()['status'] == 'cancelled'
    with TestClient(create_app(root, config, command)) as client:
        assert client.get('/api/tasks').json()[0]['id'] == task_id


def test_independent_failed_verification(setup):
    root, config = setup
    with TestClient(create_app(root, config, [sys.executable, '-c', 'pass'])) as client:
        task_id = client.post('/api/tasks', json={'task_name': 'shopping-repair'}).json()['id']
        assert wait_terminal(client, task_id)['status'] == 'failed'
        report = client.get(f'/api/tasks/{task_id}/report').json()
        assert report['before']['tests_run'] == report['after']['tests_run'] == 11
        assert report['fixed_tests_unchanged']
        assert client.get(f'/api/tasks/{task_id}/code').json()['current']


def test_validation_and_origin(setup):
    root, config = setup
    with TestClient(create_app(root, config)) as client:
        assert client.post('/api/tasks', json={'task_name': 'arbitrary'}).status_code == 422
        assert client.post('/api/tasks', json={'task_name': 'shopping-repair',
                                             'command': 'whoami'}).status_code == 422
        assert client.post('/api/tasks', json={'task_name': 'shopping-repair'},
                           headers={'Origin': 'https://example.com'}).status_code == 403
        assert client.get('/api/tasks/not-a-uuid').status_code == 404
        assert client.post('/api/shutdown').status_code == 403


def test_invalid_configuration_does_not_create_task(tmp_path):
    from agent_dev.config import ConfigurationError

    def invalid():
        raise ConfigurationError('secret must not appear')

    with TestClient(create_app(tmp_path / 'runs', invalid)) as client:
        assert not client.get('/health').json()['configuration_ready']
        result = client.post('/api/tasks', json={'task_name': 'shopping-repair'})
        assert result.status_code == 503
        assert 'secret' not in result.text
        assert client.get('/api/tasks').json() == []


def test_recovery_only_web_owned_tasks(setup):
    root, config = setup
    web = create_task(root, 'shopping-repair')
    write_json(web.run_dir / 'submitted-by-web.json', {'version': 1})
    cli = create_task(root, 'shopping-repair')
    with TestClient(create_app(root, config)) as client:
        assert client.get('/api/tasks/' + web.id).json()['reason'] == 'server_interrupted'
        assert client.get('/api/tasks/' + cli.id).json()['status'] == 'created'
        with pytest.raises(Timeout, match='lock'), TestClient(create_app(root, config)):
            pass


def test_success_report_and_allowlisted_events(setup):
    root, config = setup
    source = ('def calculate_total(unit_price_cents, quantity, discount_percent=0):\n'
              '    if min(unit_price_cents, quantity, discount_percent) < 0 '
              'or discount_percent > 100: raise ValueError()\n'
              '    return (unit_price_cents * quantity * (100-discount_percent)+50)//100\n')
    script = f"from pathlib import Path; Path('cart.py').write_text({source!r})"
    with TestClient(create_app(root, config, [sys.executable, '-c', script])) as client:
        task_id = client.post('/api/tasks', json={'task_name': 'shopping-repair'}).json()['id']
        assert wait_terminal(client, task_id)['status'] == 'succeeded'
        report = client.get(f'/api/tasks/{task_id}/report').json()
        assert report['after']['passed'] and report['fixed_tests_unchanged']
        (root / task_id / 'events.jsonl').write_text(
            '{"event_type":"ActionEvent","tool_name":"terminal","prompt":"hidden"}\n'
            '{"incomplete":', encoding='utf-8')
        assert client.get(f'/api/tasks/{task_id}/events').json() == [
            {'event_type': 'ActionEvent', 'tool_name': 'terminal'},
        ]
        assert client.get(f'/api/tasks/{task_id}/worker-config.json').status_code == 404


def test_lifespan_shutdown_cancels_active_task(setup):
    root, config = setup
    with TestClient(create_app(root, config,
                              [sys.executable, '-c', 'import time; time.sleep(30)'])) as client:
        task_id = client.post('/api/tasks', json={'task_name': 'shopping-repair'}).json()['id']
    with TestClient(create_app(root, config)) as client:
        assert client.get('/api/tasks/' + task_id).json()['status'] == 'cancelled'


def test_only_lock_owner_publishes_control_metadata(setup):
    root, config = setup
    published = []
    first = create_app(root, config)
    first.state.on_started = lambda: published.append('first')
    second = create_app(root, config)
    second.state.on_started = lambda: published.append('second')
    with TestClient(first):
        with pytest.raises(Timeout), TestClient(second):
            pass
        assert published == ['first']
