import pytest

from agent_dev.projects import ProjectStore


def test_empty_project_and_contained_files(tmp_path):
    store = ProjectStore(tmp_path / 'projects')
    project = store.create('我的网站')
    assert project['name'] == '我的网站'
    assert not (store.workspace(project['id']) / '.git').exists()
    assert store.files(project['id']) == []
    (store.workspace(project['id']) / 'index.html').write_text('<h1>Hello</h1>')
    assert store.read_file(project['id'], 'index.html') == '<h1>Hello</h1>'
    for path in ('../project.json', '/etc/passwd', '.env', 'C:/secret'):
        with pytest.raises((ValueError, FileNotFoundError)):
            store.read_file(project['id'], path)


def test_import_copies_files_but_skips_credentials_and_dependencies(tmp_path):
    source = tmp_path / 'source'
    source.mkdir()
    (source / 'main.py').write_text('print(1)')
    (source / '.env').write_text('SECRET=value')
    (source / 'node_modules').mkdir()
    (source / 'node_modules' / 'junk.js').write_text('junk')
    store = ProjectStore(tmp_path / 'projects')
    project = store.create('Imported', str(source))
    assert store.files(project['id']) == ['main.py']
    (store.workspace(project['id']) / 'main.py').write_text('print(2)')
    assert (source / 'main.py').read_text() == 'print(1)'


def test_snapshot_tracks_added_changed_and_deleted_files(tmp_path):
    store = ProjectStore(tmp_path)
    project = store.create('diff')
    workspace = store.workspace(project['id'])
    (workspace / 'old.txt').write_text('old\n')
    (workspace / 'gone.txt').write_text('gone\n')
    before = store.snapshot(project['id'])
    (workspace / 'old.txt').write_text('new\n')
    (workspace / 'gone.txt').unlink()
    (workspace / 'added.txt').write_text('added\n')
    changes = store.diff(project['id'], before)
    assert {change['status'] for change in changes} == {'added', 'modified', 'deleted'}
    assert any('-old' in change['diff'] and '+new' in change['diff'] for change in changes)


def test_symlink_outside_workspace_is_not_served(tmp_path):
    store = ProjectStore(tmp_path / 'projects')
    project = store.create('paths')
    target = tmp_path / 'outside.txt'
    target.write_text('private')
    link = store.workspace(project['id']) / 'leak.txt'
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip('symlink creation unavailable')
    assert 'leak.txt' not in store.files(project['id'])
    with pytest.raises(FileNotFoundError):
        store.read_file(project['id'], 'leak.txt')
