import os
from secrets import token_bytes

from database import DATA, Base, Session, Task, User, engine, hash_password
from tasks import TASKS


def init_db():
    DATA.mkdir(exist_ok=True)
    Base.metadata.create_all(engine)
    with Session() as db:
        for username in ("alice", "bob"):
            password = os.environ[f"{username.upper()}_PASSWORD"]
            salt = token_bytes(16)
            db.merge(User(
                username=username,
                salt=salt,
                password_hash=hash_password(password, salt),
            ))
        for name, (params, _, result) in TASKS.items():
            db.merge(Task(
                name=name,
                params_schema=params.model_json_schema(),
                result_schema=result.model_json_schema(),
            ))
        db.commit()


if __name__ == "__main__":
    init_db()
