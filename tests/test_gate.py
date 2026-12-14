"""Tests for gate openers (DS-K3GL606WX sliding gate)."""

import homeassistant.helpers.entity_registry as er
import httpx
import pytest
import respx
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.hikvision_next.const import DOMAIN, GATE_COORDINATOR
from custom_components.hikvision_next.coordinator import GATE_TOLERATED_FAILURES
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


@pytest.mark.parametrize("init_integration", [MODEL], indirect=True)
async def test_gate_diagnostics(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Tamper, fault and log counter entities follow what the gate reports."""

    def state(platform: str, key: str) -> str:
        return hass.states.get(entity_id(hass, platform, key)).state

    faults = ["tamper", "motor_sensor_fault", "obstruction", "controller_fault", "photocell", "fire_input"]
    for key in [*faults, "remote_receiver_fault"]:
        assert state("binary_sensor", key) == "off", key
    assert state("binary_sensor", "motor_encoder") == "on"
    assert state("sensor", "fault_count") == "0"
    for key in ["open_count", "tamper_count", "power_outage_count"]:
        assert state("sensor", key) == "11"
    outages = hass.states.get(entity_id(hass, "sensor", "power_outage_count"))
    assert outages.attributes["last_event"] == "2026-12-14T00:06:25-03:00"

    respx.get(f"{TEST_HOST}/ISAPI/AccessControl/GateRelatedPartsStatus").respond(
        text="<GateRelatedPartsStatus><MasterChannelController><motorSensor>Abnormal</motorSensor>"
        "<dropArm>Abnormal</dropArm><AntiDismantleStatus>1</AntiDismantleStatus>"
        "<controllerStatus>abnormal</controllerStatus><motorEncoderOnlineStatus>offline</motorEncoderOnlineStatus>"
        "</MasterChannelController></GateRelatedPartsStatus>"
    )
    respx.get(f"{TEST_HOST}/ISAPI/AccessControl/PersonnelChannelStatusOverview?format=json").respond(
        json={"IRTriggerStatus": "triggered", "fireTriggerStatus": "triggered", "componentAbnormalStatusNum": 2}
    )
    await init_integration.runtime_data.coordinators[GATE_COORDINATOR].async_refresh()
    await hass.async_block_till_done()
    for key in faults:
        assert state("binary_sensor", key) == "on", key
    assert state("binary_sensor", "motor_encoder") == "off"
    assert state("sensor", "fault_count") == "2"


@pytest.mark.parametrize("init_integration", [MODEL], indirect=True)
async def test_gate_tolerates_isolated_failures(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """A few failed polls keep the last state; a longer outage makes the gate unavailable, then it recovers."""

    coordinator = init_integration.runtime_data.coordinators[GATE_COORDINATOR]
    cover = entity_id(hass, "cover", "cover")
    url = f"{TEST_HOST}/ISAPI/AccessControl/AcsWorkStatus?format=json"

    respx.get(url).mock(side_effect=httpx.ConnectTimeout("offline"))
    for _ in range(GATE_TOLERATED_FAILURES):
        await coordinator.async_refresh()
        assert hass.states.get(cover).state == "closed"
    await coordinator.async_refresh()
    assert hass.states.get(cover).state == "unavailable"

    respx.get(url).respond(json={"AcsWorkStatus": {"doorRealStatusList": [{"doorRealStatus": ["open"]}]}})
    await coordinator.async_refresh()
    assert hass.states.get(cover).state == "open"


@pytest.mark.parametrize("init_integration", [MODEL], indirect=True)
async def test_gate_survives_unsupported_endpoints(hass: HomeAssistant, init_integration: MockConfigEntry) -> None:
    """Optional endpoints a gate model refuses don't take the gate position down."""

    for endpoint in ["GateRelatedPartsStatus", "PersonnelChannelStatusOverview?format=json"]:
        respx.get(f"{TEST_HOST}/ISAPI/AccessControl/{endpoint}").respond(status_code=404)
    coordinator = init_integration.runtime_data.coordinators[GATE_COORDINATOR]
    await coordinator.async_refresh()
    assert coordinator.last_update_success
    assert hass.states.get(entity_id(hass, "cover", "cover")).state == "closed"
