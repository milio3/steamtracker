import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
from app.models.item import TrackedItem, ItemState
from app.models.check import PriceCheck, CheckStatus
from app.models.category import Category
from app.schemas.item import TrackedItemCreate, TrackedItemUpdate
from app.services.item_service import ItemService
from app.worker.runner import execute_check

TEST_DB_URL = "sqlite:///:memory:"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

@pytest.fixture(autouse=True)
def setup_database():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()

def test_category_management(db):
    cat = ItemService.create_category(db, name="Counter-Strike 2", color="sky", appid=730)
    assert cat is not None
    assert cat.cat_id is not None
    assert cat.cat_name == "Counter-Strike 2"
    assert cat.steam_app_id == 730
    assert cat.color == "sky"

    cats_data = ItemService.get_all_categories_data(db)
    names = [c["name"] for c in cats_data]
    assert "Counter-Strike 2" in names
    assert "Sin categorizar" in names

def test_create_tracked_item(db):
    item_in = TrackedItemCreate(
        market_hash_name="StatTrak™ AWP | Ice Coaled (Factory New)",
        steam_url="https://steamcommunity.com/market/listings/730/StatTrak%E2%84%A2%20AWP%20%7C%20Ice%20Coaled%20(Factory%20New)",
        steam_app_id=730,
        target_price=75.0,
        target_price_condition="gte",
        currency="EUR",
        cron_expression="*/30 * * * *"
    )
    created = ItemService.create_item(db, item_in)
    assert created.item_id is not None
    assert created.market_hash_name is not None
    assert created.steam_app_id == 730
    assert created.target_price == 75.0
    assert created.target_price_condition == "gte"
    assert created.currency == "EUR"
    assert created.state == ItemState.ACTIVE
    assert created.next_run_at is not None

def test_update_and_toggle_item(db):
    item_in = TrackedItemCreate(
        steam_url="https://steamcommunity.com/market/listings/730/StatTrak%E2%84%A2%20AWP%20%7C%20Ice%20Coaled%20(Factory%20New)",
        target_price=60.0,
        currency="EUR"
    )
    created = ItemService.create_item(db, item_in)
    
    # Toggle a inactivo
    toggled = ItemService.toggle_state(db, created.item_id)
    assert toggled.state == ItemState.INACTIVE
    assert toggled.next_run_at is None

    # Toggle a activo
    toggled_back = ItemService.toggle_state(db, created.item_id)
    assert toggled_back.state == ItemState.ACTIVE
    assert toggled_back.next_run_at is not None

    # Actualizar target_price
    update_in = TrackedItemUpdate(target_price=80.0)
    updated = ItemService.update_item(db, created.item_id, update_in)
    assert updated.target_price == 80.0

def test_execute_check_service(db):
    item_in = TrackedItemCreate(
        steam_url="https://steamcommunity.com/market/listings/730/StatTrak%E2%84%A2%20AWP%20%7C%20Ice%20Coaled%20(Factory%20New)",
        target_price=75.0,
        currency="EUR"
    )
    created = ItemService.create_item(db, item_in)
    
    check = execute_check(db, created.item_id, trigger_type="MANUAL")
    assert check is not None
    assert check.item_id == created.item_id
    assert check.started_at is not None
    assert check.status in [CheckStatus.SUCCESS, CheckStatus.ERROR]
    if check.status == CheckStatus.SUCCESS:
        assert check.result is not None
        assert "price" in check.result["data"]
        assert "alert_triggered" in check.result["data"]
