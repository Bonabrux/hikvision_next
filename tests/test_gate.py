"""Tests for gate openers (DS-K3GL606WX sliding gate)."""

import homeassistant.helpers.entity_registry as er
import pytest
import respx
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hikvision_next.const import DOMAIN
from tests.conftest import TEST_HOST

MODEL = "DS-K3GL606WX-WB"
SERIAL = "ds_k3gl606wx_wb00000000v000000engq0000000"


def entity_id(hass: HomeAssistant, platform: str, key: str) -> str:
    return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"{SERIAL}_gate_{key}")


@pytest.mark.parametrize("init_integration", [MODEL], indirect=True)
async def test_gate(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Gate is detected before the SecurityCP probe and exposes its entities and commands."""

    device = init_integration.runtime_data
    assert device.device_info.is_gate
    assert not device.device_info.is_security_panel

    cover = entity_id(hass, "cover", "cover")
    assert hass.states.get(cover).state == "closed"
    assert hass.states.get(entity_id(hass, "sensor", "status")).state == "close"
    assert hass.states.get(entity_id(hass, "sensor", "temperature")).state == "39.0"
    assert hass.states.get(entity_id(hass, "binary_sensor", "ac_power")).state == "on"
    assert hass.states.get(entity_id(hass, "binary_sensor", "battery_low")).state == "off"
    assert hass.states.get(entity_id(hass, "binary_sensor", "emergency_stop")).state == "off"
    assert hass.states.get(entity_id(hass, "switch", "keep_open")).state == "off"
    assert hass.states.get(entity_id(hass, "switch", "lock")).state == "off"
    assert entity_id(hass, "button", "trigger")
    assert entity_id(hass, "button", "pedestrian")

    url = f"{TEST_HOST}/ISAPI/AccessControl/RemoteControl/door/1"
    route = respx.put(url).respond(text="<ResponseStatus><statusCode>1</statusCode></ResponseStatus>")

    await hass.services.async_call("cover", "open_cover", {ATTR_ENTITY_ID: cover}, blocking=True)
    assert "<cmd>trigger</cmd>" in route.calls.last.request.content.decode()

    # closed gate: close is a no-op, so the step-by-step trigger doesn't open it by accident
    await hass.services.async_call("cover", "close_cover", {ATTR_ENTITY_ID: cover}, blocking=True)
    assert route.call_count == 1

    await hass.services.async_call(
        "switch", "turn_on", {ATTR_ENTITY_ID: entity_id(hass, "switch", "keep_open")}, blocking=True
    )
    assert "<cmd>keepOpen</cmd>" in route.calls.last.request.content.decode()

    await hass.services.async_call(
        "button", "press", {ATTR_ENTITY_ID: entity_id(hass, "button", "pedestrian")}, blocking=True
    )
    assert "<cmd>pedestrian</cmd>" in route.calls.last.request.content.decode()
