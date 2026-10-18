"""Local HTTP entry point. Model work runs outside the HTTP request thread."""

import argparse
import json
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from agent_dev.config import ConfigurationError, load_config
from agent_dev.service import BusyError, TaskService
from agent_dev.tasks import write_json
from agent_dev.workbench_api import router as workbench_router


class Submission(BaseModel):
    model_config = ConfigDict(extra='forbid')
    task_name: Literal['shopping-repair']


def create_app(run_root=Path('runs'), config_provider=load_config, worker_command=None):
    @asynccontextmanager
    async def lifespan(app):
        app.state.service = TaskService(run_root, config_provider, worker_command)
        try:
            on_started = getattr(app.state, 'on_started', None)
            if on_started is not None:
                on_started()
            yield
        finally:
            app.state.service.close()

    app = FastAPI(title='Agent Dev Platform', lifespan=lifespan)
    app.include_router(workbench_router)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=['localhost', '127.0.0.1', 'testserver'])

    @app.middleware('http')
    async def origin_check(request: Request, call_next):
        origin = request.headers.get('origin')
        if request.method not in {'GET', 'HEAD', 'OPTIONS'} and origin:
            expected = urlsplit(str(request.base_url))
            supplied = urlsplit(origin)
            if (supplied.scheme, supplied.netloc) != (expected.scheme, expected.netloc):
                from fastapi.responses import JSONResponse
                return JSONResponse({'detail': 'Cross-origin request rejected'}, status_code=403)
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.exception_handler(FileNotFoundError)
    async def missing(request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'Task not found'}, status_code=404)

    @app.exception_handler(BusyError)
    async def busy(request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'A task is active or cannot be cancelled'}, status_code=409)

    @app.exception_handler(ConfigurationError)
    async def configuration_error(request, error):
        from fastapi.responses import JSONResponse
        return JSONResponse({'detail': 'Configure the model locally before submitting'},
                            status_code=503)

    @app.get('/', response_class=HTMLResponse)
    def index():
        return (Path(__file__).parent / 'web' / 'index.html').read_text(encoding='utf-8')

    @app.get('/practice', response_class=HTMLResponse)
    def practice():
        return (Path(__file__).parent / 'web' / 'practice.html').read_text(encoding='utf-8')

    @app.get('/assets/{name}')
    def assets(name: str):
        if name not in {'workbench.js', 'workbench.css'}:
            raise FileNotFoundError
        return FileResponse(Path(__file__).parent / 'web' / name)

    @app.get('/health')
    def health():
        ready = True
        try:
            config_provider().validate()
        except ConfigurationError:
            ready = False
        return {'service': 'agent-dev-platform', 'status': 'ok', 'configuration_ready': ready,
                'active_task_id': app.state.service.active}

    @app.post('/api/tasks', status_code=202)
    def submit(body: Submission):
        try:
            return app.state.service.submit()
        except ConfigurationError:
            raise HTTPException(503, 'Configure the model locally before submitting') from None

    @app.get('/api/tasks')
    def listing():
        return app.state.service.list_tasks()

    @app.get('/api/tasks/{task_id}')
    def detail(task_id: str):
        return app.state.service.get_task(task_id)

    @app.get('/api/tasks/{task_id}/report')
    def report(task_id: str):
        return app.state.service.report(task_id)

    @app.get('/api/tasks/{task_id}/events')
    def events(task_id: str):
        return app.state.service.events(task_id)

    @app.get('/api/tasks/{task_id}/code')
    def code(task_id: str):
        return app.state.service.code(task_id)

    @app.post('/api/tasks/{task_id}/cancel', status_code=202)
    def cancel(task_id: str):
        app.state.service.cancel(task_id)
        return {'id': task_id, 'cancellation_requested': True}

    @app.post('/api/shutdown', status_code=202)
    def shutdown(request: Request):
        token = getattr(app.state, 'control_token', None)
        if not token or not secrets.compare_digest(request.headers.get('X-Control-Token', ''), token):
            raise HTTPException(403, 'Local control token required')
        app.state.request_shutdown()
        return {'shutdown_requested': True}

    return app


def main():
    import uvicorn

    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8011)
    args = parser.parse_args()
    settings = Path('local-settings.json')
    if settings.exists():
        data = json.loads(settings.read_text(encoding='utf-8-sig'))
        for key, variable in {'model': 'AGENT_DEV_MODEL', 'auth_mode': 'AGENT_DEV_AUTH_MODE',
                              'persistence_dir': 'OH_PERSISTENCE_DIR'}.items():
            if key in data:
                os.environ[variable] = str(data[key])
    runtime = Path('.runtime')
    runtime.mkdir(exist_ok=True)
    token = secrets.token_urlsafe(32)
    app = create_app()
    app.state.control_token = token
    server = uvicorn.Server(uvicorn.Config(app, host='127.0.0.1', port=args.port))
    app.state.request_shutdown = lambda: setattr(server, 'should_exit', True)
    def publish_runtime():
        # Publish control information only after acquiring the task-directory owner lock.
        (runtime / 'control-token').write_text(token, encoding='utf-8')
        write_json(runtime / 'server.json', {'pid': os.getpid(), 'port': args.port,
                                            'project': str(Path.cwd().resolve())})

    app.state.on_started = publish_runtime
    server.run()


if __name__ == '__main__':
    main()
