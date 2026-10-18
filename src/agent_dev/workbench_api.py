"""Project APIs; only project-owned paths may be browsed or previewed."""

import mimetypes

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, field_validator

from agent_dev.acceptance import AcceptancePolicy

router = APIRouter(prefix='/api/projects')


class ProjectInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)
    source_path: str | None = Field(default=None, max_length=1024)


class MessageInput(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    text: str = Field(min_length=1, max_length=6000)

    @field_validator('text')
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError('Enter a development request')
        return value


@router.get('')
def projects(request: Request):
    return request.app.state.service.projects.list()


@router.post('', status_code=201)
def create(body: ProjectInput, request: Request):
    try:
        return request.app.state.service.projects.create(body.name, body.source_path)
    except ValueError as error:
        raise HTTPException(400, str(error)) from None


@router.get('/{project_id}')
def detail(project_id: str, request: Request):
    return request.app.state.service.project_detail(project_id)


@router.post('/{project_id}/messages', status_code=202)
def message(project_id: str, body: MessageInput, request: Request):
    return request.app.state.service.submit_development(project_id, body.text)


@router.get('/{project_id}/files')
def files(project_id: str, request: Request):
    return request.app.state.service.projects.files(project_id)


@router.get('/{project_id}/acceptance')
def acceptance(project_id: str, request: Request):
    return request.app.state.service.projects.acceptance_policy(project_id).model_dump()


@router.put('/{project_id}/acceptance')
def save_acceptance(project_id: str, body: AcceptancePolicy, request: Request):
    return request.app.state.service.save_policy(project_id, body)


@router.post('/{project_id}/verify', status_code=202)
def verify(project_id: str, request: Request):
    return request.app.state.service.submit_verification(project_id)


@router.get('/{project_id}/file')
def file(project_id: str, path: str, request: Request):
    try:
        return {'path': path,
                'content': request.app.state.service.projects.read_file(project_id, path)}
    except ValueError as error:
        raise HTTPException(415, str(error)) from None


@router.get('/{project_id}/changes')
def changes(project_id: str, request: Request):
    return request.app.state.service.changes(project_id)


@router.get('/{project_id}/preview/{path:path}')
def preview(project_id: str, path: str, request: Request):
    project_file = request.app.state.service.projects.path(project_id, path)
    media_type = mimetypes.guess_type(str(project_file))[0] or 'application/octet-stream'
    if project_file.suffix.lower() not in {
        '.html', '.htm', '.css', '.js', '.mjs', '.svg', '.png', '.jpg', '.jpeg', '.gif',
        '.ico', '.webp', '.woff', '.woff2', '.json', '.txt',
    }:
        raise FileNotFoundError
    return Response(project_file.read_bytes(), media_type=media_type, headers={
        'Content-Security-Policy': "sandbox allow-scripts; default-src 'self' data: blob:; "
        "script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
        "connect-src 'none'; base-uri 'none'; form-action 'none'",
        'Cross-Origin-Resource-Policy': 'cross-origin',
        'Access-Control-Allow-Origin': 'null',
    })
