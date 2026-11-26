import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from fastapi.testclient import TestClient

from app.main import app
from app.database import Base, get_db
from app.models.user import User, UserRole

@pytest.fixture
def temp_db(tmp_path):
    """Creates an isolated temporary SQLite database for testing."""
    db_file = tmp_path / "test_session.db"
    db_url = f"sqlite:///{db_file}"
    engine = create_engine(db_url, connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()

    admin_user = User(
        id=1,
        email="admin@schemematch.gov.in",
        hashed_password="fakepasswordhash",
        full_name="System Admin",
        role=UserRole.ADMIN,
    )
    session.add(admin_user)
    session.commit()

    yield session, db_url

    session.close()
    engine.dispose()


@pytest.fixture
def api_client(temp_db):
    """TestClient wired to the temporary test database."""
    session, _ = temp_db

    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    from app.api.deps import get_current_active_user
    admin = session.query(User).filter(User.id == 1).first()
    app.dependency_overrides[get_current_active_user] = lambda: admin

    client = TestClient(app)
    yield client
    app.dependency_overrides.clear()
