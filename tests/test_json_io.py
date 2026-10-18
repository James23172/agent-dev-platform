import os
from pathlib import Path

import pytest

from agent_dev.tasks import read_json, write_json


def test_transient_windows_read_sharing_error_is_retried(tmp_path, monkeypatch):
    path = tmp_path / 'task.json'
    write_json(path, {'status': 'verifying'})
    original = Path.read_text
    attempts = []

    def locked_once(self, *args, **kwargs):
        attempts.append(1)
        if len(attempts) == 1:
            raise PermissionError('file sharing collision')
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', locked_once)
    assert read_json(path)['status'] == 'verifying'
    assert len(attempts) == 2


def test_transient_replace_error_retries_and_persistent_errors_surface(tmp_path, monkeypatch):
    path = tmp_path / 'task.json'
    original = os.replace
    attempts = []

    def locked_once(*args):
        attempts.append(1)
        if len(attempts) == 1:
            raise PermissionError('reader still closing')
        return original(*args)

    monkeypatch.setattr(os, 'replace', locked_once)
    write_json(path, {'status': 'succeeded'})
    assert read_json(path)['status'] == 'succeeded'
    assert len(attempts) == 2

    def always_locked(*args, **kwargs):
        raise PermissionError('genuine denied permission')

    monkeypatch.setattr(Path, 'read_text', always_locked)
    with pytest.raises(PermissionError, match='genuine'):
        read_json(path)
