"""Platform-owned project folders, bounded file access and text changes."""

import difflib
import hashlib
import json
import shutil
from pathlib import Path, PureWindowsPath
from uuid import UUID, uuid4

from agent_dev.tasks import now, write_json

SKIP = {'node_modules', 'venv', 'env', '__pycache__', 'dist', 'build', 'target',
        'auth', 'credentials', 'secrets', 'conversations'}
SENSITIVE = {'local-settings.json', 'worker-config.json', 'credentials.json', 'config.toml',
             'id_rsa', 'id_ed25519', 'package-lock.json', 'uv.lock'}
ASSETS = {'.html', '.htm', '.css', '.js', '.mjs', '.json', '.txt', '.md', '.py', '.java',
          '.ts', '.tsx', '.jsx', '.vue', '.xml', '.yaml', '.yml', '.toml', '.sql', '.csv',
          '.svg', '.png', '.jpg', '.jpeg', '.gif', '.ico', '.webp', '.woff', '.woff2'}
MAX_FILES = 500
MAX_FILE_BYTES = 256_000
MAX_TOTAL_BYTES = 5_000_000


def allowed(relative: Path) -> bool:
    return (not relative.is_absolute() and not PureWindowsPath(str(relative)).drive
            and all(part not in {'..', '.'} and not part.startswith('.')
                    and part.lower() not in SKIP for part in relative.parts)
            and relative.name.lower() not in SENSITIVE
            and relative.suffix.lower() in ASSETS)


class ProjectStore:
    def __init__(self, root: Path):
        self.root = root.resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def directory(self, project_id: str) -> Path:
        try:
            if str(UUID(project_id)) != project_id:
                raise ValueError
        except (ValueError, AttributeError):
            raise FileNotFoundError from None
        directory = self.root / project_id
        if directory.is_symlink() or not directory.is_dir():
            raise FileNotFoundError
        return directory

    def get(self, project_id):
        return json.loads((self.directory(project_id) / 'project.json').read_text('utf-8'))

    def acceptance_policy(self, project_id):
        from agent_dev.acceptance import AcceptancePolicy

        path = self.directory(project_id) / 'acceptance-policy.json'
        return AcceptancePolicy.model_validate_json(path.read_text('utf-8')) if path.exists() else (
            AcceptancePolicy())

    def save_acceptance_policy(self, project_id, policy):
        write_json(self.directory(project_id) / 'acceptance-policy.json', policy.model_dump())

    def list(self):
        result = []
        for directory in self.root.iterdir():
            try:
                result.append(self.get(directory.name))
            except (FileNotFoundError, ValueError):
                continue
        return sorted(result, key=lambda p: p['created_at'], reverse=True)

    def workspace(self, project_id):
        path = self.directory(project_id) / 'workspace'
        if path.is_symlink() or not path.resolve().is_relative_to(self.root):
            raise FileNotFoundError
        return path

    def create(self, name: str, source: str | None = None):
        name = name.strip()
        if not 1 <= len(name) <= 80:
            raise ValueError('Project name must be 1..80 characters')
        origin = Path(source).expanduser().resolve() if source else None
        if origin and (not origin.is_dir() or origin.is_relative_to(self.root)
                       or self.root.is_relative_to(origin)):
            raise ValueError('Choose a project folder outside the platform storage')
        project_id = str(uuid4())
        directory = self.root / project_id
        workspace = directory / 'workspace'
        workspace.mkdir(parents=True)
        copied = 0
        size = 0
        try:
            if origin:
                for path in self._walk(origin):
                    if copied >= MAX_FILES or size + path.stat().st_size > MAX_TOTAL_BYTES:
                        raise ValueError('Import exceeds 500 files / 5 MB; choose a smaller folder')
                    destination = workspace / path.relative_to(origin)
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, destination)
                    copied += 1
                    size += path.stat().st_size
            project = {'id': project_id, 'name': name, 'created_at': now(),
                       'source_kind': 'local_copy' if origin else 'empty', 'imported_files': copied}
            write_json(directory / 'project.json', project)
            return project
        except BaseException:
            # This UUID folder was just created by this invocation, inside self.root.
            shutil.rmtree(directory)
            raise

    def _walk(self, root):
        def visit(folder):
            for path in sorted(folder.iterdir()):
                if path.is_symlink() or not path.resolve().is_relative_to(root):
                    continue
                relative = path.relative_to(root)
                if path.is_dir():
                    if not path.name.startswith('.') and path.name.lower() not in SKIP:
                        yield from visit(path)
                elif (allowed(relative) and path.is_file()
                      and path.stat().st_size <= MAX_FILE_BYTES):
                    yield path
        yield from visit(root)

    def files(self, project_id):
        root = self.workspace(project_id)
        return [path.relative_to(root).as_posix() for path in self._walk(root)][:MAX_FILES]

    def path(self, project_id, relative):
        root = self.workspace(project_id)
        relative_path = Path(relative.replace('\\', '/'))
        if not allowed(relative_path):
            raise FileNotFoundError
        path = root / relative_path
        if (not path.resolve().is_relative_to(root) or path.is_symlink() or not path.is_file()
                or any(parent.is_symlink() for parent in path.parents if parent != root.parent)
                or path.stat().st_size > MAX_FILE_BYTES):
            raise FileNotFoundError
        return path

    def read_file(self, project_id, relative):
        try:
            return self.path(project_id, relative).read_text(encoding='utf-8-sig')
        except UnicodeError:
            raise ValueError('Binary file; use preview for supported assets') from None

    def snapshot(self, project_id):
        files = {}
        total = 0
        for name in self.files(project_id):
            try:
                text = self.read_file(project_id, name)
            except (UnicodeError, ValueError, FileNotFoundError):
                continue
            total += len(text.encode('utf-8'))
            if total > MAX_TOTAL_BYTES:
                break
            files[name] = text
        return files

    def test_hashes(self, project_id):
        files = set(self.files(project_id))
        protected = {name for name in files
                     if Path(name).name.startswith('test') and name.endswith('.py')}
        for name in tuple(protected):
            for parent in Path(name).parents:
                initializer = (parent / '__init__.py').as_posix()
                if initializer in files:
                    protected.add(initializer)
        return {name: hashlib.sha256(self.path(project_id, name).read_bytes()).hexdigest()
                for name in protected}

    def diff(self, project_id, before):
        after = self.snapshot(project_id)
        changes = []
        for name in sorted(before.keys() | after.keys()):
            if before.get(name) == after.get(name):
                continue
            patch = ''.join(difflib.unified_diff(
                before.get(name, '').splitlines(keepends=True),
                after.get(name, '').splitlines(keepends=True),
                fromfile='before/' + name, tofile='after/' + name))
            changes.append({'path': name, 'status': 'added' if name not in before else
                            'deleted' if name not in after else 'modified', 'diff': patch[:60000]})
        return changes
