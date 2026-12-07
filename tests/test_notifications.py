import datetime
from unittest.mock import MagicMock, patch
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database.session import Base
from app.models.item import TrackedItem, ItemState
from app.models.alert import ItemAlert, AlertStatus
from app.models.check import PriceCheck, CheckStatus
from app.schemas.item import TrackedItemCreate, TrackedItemUpdate
from app.services.item_service import ItemService
from app.services.notification_service import NotificationService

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


def test_cooldown_logic():
    now = datetime.datetime(2026, 8, 24, 12, 0, 0)
    
    # Sin envío previo -> siempre expira (puede enviar)
    assert NotificationService.is_cooldown_expired(None, "1d", now=now) is True
    assert NotificationService.is_cooldown_expired(None, "always", now=now) is True
    assert NotificationService.is_cooldown_expired(None, "once", now=now) is True

    # Cooldown 'always'
    last_sent = now - datetime.timedelta(minutes=1)
    assert NotificationService.is_cooldown_expired(last_sent, "always", now=now) is True

    # Cooldown 'once'
    assert NotificationService.is_cooldown_expired(last_sent, "once", now=now) is False

    # Cooldown '1h'
    assert NotificationService.is_cooldown_expired(now - datetime.timedelta(minutes=30), "1h", now=now) is False
    assert NotificationService.is_cooldown_expired(now - datetime.timedelta(minutes=61), "1h", now=now) is True

    # Cooldown '6h'
    assert NotificationService.is_cooldown_expired(now - datetime.timedelta(hours=5), "6h", now=now) is False
    assert NotificationService.is_cooldown_expired(now - datetime.timedelta(hours=6, minutes=1), "6h", now=now) is True

    # Cooldown '1d'
    assert NotificationService.is_cooldown_expired(now - datetime.timedelta(hours=23), "1d", now=now) is False
    assert NotificationService.is_cooldown_expired(now - datetime.timedelta(hours=24, minutes=1), "1d", now=now) is True


def test_format_alert_message():
    item = TrackedItem(
        market_hash_name="AK-47 | Redline (Field-Tested)",
        steam_url="https://steamcommunity.com/market/listings/730/AK-47%20%7C%20Redline%20(Field-Tested)",
        target_price=12.50,
        currency="EUR"
    )
    msg = NotificationService.format_alert_message(item, current_price=11.90)

    # Verificar formato exacto de 3 líneas con SteamTracker en negrita y sin línea de Artículo
    expected_msg = (
        "🟢 Alerta de precio en <b>SteamTracker</b>\n"
        "💰 Precio actual: <code>11,90 €</code> (Objetivo: <code>12,50 €</code>)\n"
        "🔗 Ver en Steam Community Market: https://steamcommunity.com/market/listings/730/AK-47%20%7C%20Redline%20(Field-Tested)"
    )
    assert msg == expected_msg

    # Verificar que NO contiene el texto eliminado ni etiquetas <a ...>
    assert "Artículo:" not in msg
    assert "📦" not in msg
    assert "¡Objetivo de precio alcanzado!" not in msg
    assert "🎯" not in msg
    assert "<a " not in msg
    assert "</a>" not in msg

    # Verificar que NO contiene la fecha de detección ni condición
    assert "Detectado:" not in msg
    assert "Condición:" not in msg


def test_format_alert_message_fallback_url():
    item = TrackedItem(
        market_hash_name="Kingdom 50th Anniversary Coin",
        steam_url=None,
        steam_app_id=3678970,
        target_price=0.06,
        currency="EUR"
    )
    msg = NotificationService.format_alert_message(item, current_price=0.06)

    assert "https://steamcommunity.com/market/listings/3678970/Kingdom%2050th%20Anniversary%20Coin" in msg
    assert "<code>0,06 €</code> (Objetivo: <code>0,06 €</code>)" in msg


def test_item_notifications_crud(db):
    item_in = TrackedItemCreate(
        market_hash_name="AWP | Asiimov (Field-Tested)",
        steam_url="https://steamcommunity.com/market/listings/730/AWP%20%7C%20Asiimov%20(Field-Tested)",
        steam_app_id=730,
        target_price=90.0,
        target_price_condition="lte",
        currency="EUR",
        telegram_notifications_enabled=True,
        alert_cooldown="6h"
    )
    created = ItemService.create_item(db, item_in)
    assert created.telegram_notifications_enabled is True
    assert created.alert_cooldown == "6h"
    assert created.last_alert_sent_at is None

    # Actualizar cooldown y desactivar notificaciones
    update_in = TrackedItemUpdate(
        telegram_notifications_enabled=False,
        alert_cooldown="1d"
    )
    updated = ItemService.update_item(db, created.item_id, update_in)
    assert updated.telegram_notifications_enabled is False
    assert updated.alert_cooldown == "1d"


@patch("httpx.Client.post")
def test_process_item_alert_success_and_cooldown(mock_post, db):
    # Mock de respuesta exitosa de m3NotifyBot
    mock_response = MagicMock()
    mock_response.status_code = 202
    mock_response.json.return_value = {"status": "accepted", "id": 42}
    mock_post.return_value = mock_response

    item = TrackedItem(
        market_hash_name="M4A4 | The Emperor (Field-Tested)",
        steam_url="https://steamcommunity.com/market/listings/730/M4A4%20%7C%20The%20Emperor%20(Field-Tested)",
        steam_app_id=730,
        target_price=15.0,
        target_price_condition="lte",
        currency="EUR",
        telegram_notifications_enabled=True,
        alert_cooldown="1d",
        state=ItemState.ACTIVE,
        cron_expression="*/30 * * * *"
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    # 1. Primer disparo de alerta -> Debe enviar
    alert = NotificationService.process_item_alert(db, item, check=None, current_price=14.50)
    assert alert is not None
    assert alert.status == AlertStatus.SENT
    assert alert.response_id == 42
    assert alert.sent_at is not None
    assert item.last_alert_sent_at is not None
    assert mock_post.call_count == 1
    assert mock_post.call_args.kwargs["json"]["include_header"] is False
    assert mock_post.call_args.kwargs["json"]["message_html"] is True

    # 2. Segundo disparo inmediato -> Omitido por cooldown de 1d
    second_alert = NotificationService.process_item_alert(db, item, check=None, current_price=14.20)
    assert second_alert is None
    assert mock_post.call_count == 1  # No se incrementó


@patch("httpx.Client.post")
def test_process_item_alert_failure(mock_post, db):
    # Mock de fallo en m3NotifyBot
    mock_response = MagicMock()
    mock_response.status_code = 502
    mock_response.text = "Telegram Gateway Error"
    mock_post.return_value = mock_response

    item = TrackedItem(
        market_hash_name="Desert Eagle | Printstream (Field-Tested)",
        steam_url="https://steamcommunity.com/market/listings/730/Desert%20Eagle%20%7C%20Printstream%20(Field-Tested)",
        steam_app_id=730,
        target_price=35.0,
        target_price_condition="lte",
        currency="EUR",
        telegram_notifications_enabled=True,
        alert_cooldown="always",
        state=ItemState.ACTIVE,
        cron_expression="*/30 * * * *"
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    alert = NotificationService.process_item_alert(db, item, check=None, current_price=34.00)
    assert alert is not None
    assert alert.status == AlertStatus.FAILED
    assert alert.error_message is not None
    assert "Error HTTP 502" in alert.error_message
    assert item.last_alert_sent_at is None  # No debe marcarse como enviado si falló
