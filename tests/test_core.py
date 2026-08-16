import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
from app.models.script import Script, ScriptState
from app.schemas.script import ScriptCreate
from app.services.script_service import ScriptService
from app.plugins.registry import registry
from app.plugins.skinsmonkey.plugin import SteamMarketTrackerPlugin
from app.worker.runner import execute_script

TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    registry.register(SteamMarketTrackerPlugin())
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

def test_plugin_metadata():
    plugin = registry.get("skinsmonkey")
    assert plugin is not None
    assert "steam_url" in plugin.metadata.config_schema_fields

def test_create_script_with_steam_url(db):
    script_in = ScriptCreate(
        name="StatTrak AWP Ice Coaled",
        plugin_type="skinsmonkey",
        cron_expression="*/30 * * * *",
        config={
            "steam_url": "https://steamcommunity.com/market/listings/730/StatTrak%E2%84%A2%20AWP%20%7C%20Ice%20Coaled%20(Factory%20New)",
            "target_price": 75.0,
            "currency": "USD"
        }
    )
    created = ScriptService.create_script(db, script_in)
    assert created.id is not None
    assert created.config["market_hash_name"] == "StatTrak™ AWP | Ice Coaled (Factory New)"
    assert created.state == ScriptState.ACTIVE
    assert created.next_run_at is not None

def test_execute_steam_tracker(db):
    script_in = ScriptCreate(
        name="StatTrak AWP Test",
        plugin_type="skinsmonkey",
        cron_expression="*/30 * * * *",
        config={
            "steam_url": "https://steamcommunity.com/market/listings/730/StatTrak%E2%84%A2%20AWP%20%7C%20Ice%20Coaled%20(Factory%20New)",
            "target_price": 90.0,
            "currency": "USD"
        }
    )
    created = ScriptService.create_script(db, script_in)
    execution = execute_script(db, created.id)
    assert execution is not None
    assert execution.status == "SUCCESS"
    assert execution.result["success"] is True
    assert "price" in execution.result["data"]
    assert "steam_url" in execution.result["data"]
