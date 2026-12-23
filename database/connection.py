import os
import sqlite3
from pathlib import Path

from database.seed import seed

HERE = Path(__file__).resolve().parent


def connect(path=None):
    db_path = Path(path or os.environ.get("EXPIM_DB") or HERE.parent / "data" / "expim.sqlite3")
    db_path.parent.mkdir(exist_ok=True, parents=True)
    db = sqlite3.connect(db_path, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version == 0:
            with db:
                db.executescript("BEGIN IMMEDIATE;\n" + (HERE / "schema.sql").read_text("utf-8"))
                if not db.execute("PRAGMA user_version").fetchone()[0]:
                    seed(db)
                    db.execute("PRAGMA user_version=1")
        elif version != 1:
            raise ValueError("Неподдерживаемая версия базы EXPIM.")
        return db
    except Exception:
        db.close()
        raise
