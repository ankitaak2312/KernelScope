import pytest
from sqlalchemy import create_engine

from app.database import db


@pytest.fixture
def tmpdb(tmp_path):
    # a throwaway database so tests never touch kernelscope.db
    eng = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}", connect_args={"check_same_thread": False}
    )
    db.Base.metadata.create_all(eng)
    db.Session.configure(bind=eng)
    yield eng
    db.Session.configure(bind=db.engine)
    eng.dispose()