import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
from app.models.script import Script, ScriptState
from app.schemas.script import ScriptCreate
from app.services.script_service import ScriptService
from app.plugins.registry import registry
from app.plugins.skinsmonkey.plugin import SkinsMonkeyTrackerPlugin
from app.worker.runner import execute_script, compute_next_run

# Configurar BD SQLite en memoria para tests
TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    # Registrar plugins manualmente para testing
    registry.register(SkinsMonkeyTrackerPlugin())
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

def test_plugin_discovery_and_metadata():
    plugin = registry.get("skinsmonkey")
    assert plugin is not None
    assert plugin.metadata.id == "skinsmonkey"
    assert "item_name" in plugin.metadata.config_schema_fields

def test_create_and_get_script(db):
    script_in = ScriptCreate(
        name="Test Tracker",
        description="Testing skinsmonkey plugin",
        plugin_type="skinsmonkey",
        cron_expression="*/15 * * * *",
        config={
            "item_name": "AK-47 | Redline (Field-Tested)",
            "target_price": 10.5,
            "currency": "EUR"
        }
    )
    created = ScriptService.create_script(db, script_in)
    assert created.id is not None
    assert created.state == ScriptState.INACTIVE
    assert created.config["item_name"] == "AK-47 | Redline (Field-Tested)"

    fetched = ScriptService.get_script_by_id(db, created.id)
    assert fetched.name == "Test Tracker"

def test_toggle_state(db):
    script_in = ScriptCreate(
        name="Toggle Script",
        plugin_type="skinsmonkey",
        cron_expression="*/30 * * * *",
        config={"item_name": "M4A4 | Asiimov"}
    )
    created = ScriptService.create_script(db, script_in)
    assert created.state == ScriptState.INACTIVE
    assert created.next_run_at is None

    # Activar
    active_script = ScriptService.toggle_state(db, created.id)
    assert active_script.state == ScriptState.ACTIVE
    assert active_script.next_run_at is not None

    # Desactivar
    inactive_script = ScriptService.toggle_state(db, created.id)
    assert inactive_script.state == ScriptState.INACTIVE
    assert inactive_script.next_run_at is None

def test_execute_script_runner(db):
    script_in = ScriptCreate(
        name="Execution Test",
        plugin_type="skinsmonkey",
        cron_expression="*/30 * * * *",
        config={
            "item_name": "AWP | Atheris",
            "target_price": 5.0,
            "currency": "EUR"
        }
    )
    created = ScriptService.create_script(db, script_in)
    
    # Ejecutar script
    execution = execute_script(db, created.id)
    assert execution is not None
    assert execution.status == "SUCCESS"
    assert execution.result is not None
    assert execution.result["success"] is True
    assert "price" in execution.result["data"]
    assert execution.finished_at is not None

    # Verificar que el historial quedó registrado
    executions = ScriptService.get_executions_for_script(db, created.id)
    assert len(executions) == 1
    assert executions[0].id == execution.id
