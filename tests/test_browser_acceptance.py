import os

import pytest

from agent_dev.acceptance import AcceptancePolicy, run_acceptance
from agent_dev.projects import ProjectStore


@pytest.mark.skipif(os.environ.get('AGENT_DEV_BROWSER_TESTS') != '1',
                    reason='enable browser integration with AGENT_DEV_BROWSER_TESTS=1')
@pytest.mark.parametrize('variant,expected', [('good', 'passed'), ('wrong', 'failed'),
                                             ('broken', 'failed')])
def test_real_browser_functional_checks(tmp_path, variant, expected):
    store = ProjectStore(tmp_path / 'projects')
    project = store.create('Counter')
    workspace = store.workspace(project['id'])
    html = ('<!doctype html><meta charset="utf-8"><output id="count">0</output>'
            '<button onclick="count.textContent=Number(count.textContent)+1">加一</button>'
            '<button onclick="count.textContent=0">归零</button>')
    if variant == 'broken':
        html += '<script>throw new Error("broken")</script>'
    (workspace / 'index.html').write_text(html, encoding='utf-8')
    policy = AcceptancePolicy(mode='browser', steps=[
        {'action': 'text', 'text': '0'}, {'action': 'click', 'text': '加一'},
        {'action': 'text', 'text': '2' if variant == 'wrong' else '1'},
        {'action': 'click', 'text': '归零'}, {'action': 'text', 'text': '0'},
    ])
    result = run_acceptance(store, project['id'], policy, tmp_path / 'report')
    assert result['status'] == expected
    assert result['coverage'] == 'functional'


@pytest.mark.skipif(os.environ.get('AGENT_DEV_BROWSER_TESTS') != '1', reason='browser opt-in')
def test_fill_labelled_number_input(tmp_path):
    store = ProjectStore(tmp_path / 'projects')
    project = store.create('Form')
    (store.workspace(project['id']) / 'index.html').write_text(
        '<label for="qty">数量</label><input id="qty" type="number">'
        '<output id="value">0</output><script>'
        'qty.oninput=()=>value.textContent=qty.value;</script>', encoding='utf-8')
    result = run_acceptance(store, project['id'], AcceptancePolicy(mode='browser', steps=[
        {'action': 'fill', 'text': '数量', 'value': '5'}, {'action': 'text', 'text': '5'},
    ]), tmp_path / 'form')
    assert result['status'] == 'passed'
