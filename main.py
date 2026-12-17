from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from secrets import compare_digest, token_urlsafe
from time import time
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from database import Result, Run, Task, Token, User, get_db, hash_password
from tasks import TASKS, execute

app = FastAPI()
pool = ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn"))
DB = Annotated[Session, Depends(get_db)]


class Login(BaseModel):
    username: str
    password: str


class RunRequest(BaseModel):
    task: str
    params: dict


@app.post("/login")
def login(data: Login, db: DB):
    user = db.get(User, data.username)
    if not user or not compare_digest(
        user.password_hash, hash_password(data.password, user.salt)
    ):
        raise HTTPException(401, "Неверный логин или пароль")
    token = Token(
        value=token_urlsafe(),
        username=user.username,
        expires_at=int(time()) + 3600,
    )
    db.add(token)
    db.commit()
    return {"token": token.value}


def current_user(
    db: DB, auth: HTTPAuthorizationCredentials = Depends(HTTPBearer())
):
    token = db.get(Token, auth.credentials)
    if not token or token.expires_at <= time():
        raise HTTPException(401, "Недействительный токен")
    return token.username


Username = Annotated[str, Depends(current_user)]


def own_run(run_id: int, username: Username, db: DB):
    run = db.get(Run, run_id)
    if not run or run.username != username:
        raise HTTPException(404, "Запуск не найден")
    return run


OwnRun = Annotated[Run, Depends(own_run)]


@app.get("/tasks")
def list_tasks(username: Username, db: DB):
    return db.scalars(select(Task).where(Task.name.in_(TASKS.keys()))).all()


@app.post("/runs", status_code=202)
def start_run(data: RunRequest, username: Username, db: DB):
    if data.task not in TASKS:
        raise HTTPException(422, "Неизвестная задача")
    params_model, _, _ = TASKS[data.task]
    try:
        params = params_model.model_validate(data.params)
    except ValidationError as error:
        raise HTTPException(422, error.errors()) from error
    run = Run(username=username, task=data.task, params=params.model_dump())
    db.add(run)
    db.commit()
    pool.submit(execute, run.id)
    return {"id": run.id}


@app.get("/runs")
def list_runs(username: Username, db: DB):
    return db.scalars(select(Run).where(Run.username == username)).all()


@app.get("/runs/{run_id}")
def get_run(run: OwnRun, db: DB):
    result = db.get(Result, run.id)
    return {
        "id": run.id,
        "task": run.task,
        "status": run.status,
        "error": run.error,
        "result": result.data if result else None,
        "file": result.file if result else None,
    }


@app.get("/runs/{run_id}/file")
def download(run: OwnRun, db: DB):
    result = db.get(Result, run.id)
    if not result:
        raise HTTPException(404, "Результата нет")
    return FileResponse(result.file, filename=f"{run.id}.json")
