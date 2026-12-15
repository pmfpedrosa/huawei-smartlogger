"""Exercise the actual admin-only setup panel API and entity selection persistence."""

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.helpers import translation
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.huawei_smartlogger.const import DOMAIN
from custom_components.huawei_smartlogger.gateway import Reading

POWER = "logger:0:40525"
METER_TOTAL = "meter:11:32341"


async def readings(self, variables):
    return {v.key: Reading(12.5, v.unit) for v in variables if v.selectable}


async def start_flow(hass):
    result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(result["flow_id"], dict(
        name="Plant A", host="plant-a", port=502, unit_id=0, timeout=1,
        retries=0, request_delay=0, poll_interval=30, devices=""))
    for _ in range(6):
        if result["type"] == "form" and result["step_id"] == "open_configuration":
            break
        await hass.async_block_till_done()
        result = await hass.config_entries.flow.async_configure(result["flow_id"])
    assert result["type"] == "form" and result["step_id"] == "open_configuration"
    return result["flow_id"]


async def command(client, request_id, flow_id, action="get", **data):
    await client.send_json(dict(id=request_id, type=f"{DOMAIN}/configuration", flow_id=flow_id,
                               action=action, **data))
    return await client.receive_json()


@pytest.mark.parametrize("scope", ["config", "options"])
async def test_native_form_has_translatable_link_and_submit_preserves_draft(hass, scope):
    """The native HA dialog must show a usable link for setup AND options."""
    if scope == "options":
        existing = MockConfigEntry(domain=DOMAIN, title="Plant A", data=dict(
            name="Plant A", host="plant-a", unit_id=0, devices=""),
            options={"variables": [POWER]}, unique_id="plant-a:502:0")
        existing.add_to_hass(hass)
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        if scope == "config":
            flow_id = await start_flow(hass)
            manager = hass.config_entries.flow
        else:
            manager = hass.config_entries.options
            result = await manager.async_init(existing.entry_id)
            for _ in range(6):
                if result["type"] == "form":
                    break
                await hass.async_block_till_done()
                result = await manager.async_configure(result["flow_id"])
            flow_id = result["flow_id"]
        result = await manager.async_configure(flow_id, {})
        assert result["type"] == "form"
        assert result["step_id"] == "open_configuration"  # Never reuse the cached old "variables" text.
        strings = await translation.async_get_translations(hass, "en", scope, {DOMAIN})
        key = f"component.{DOMAIN}.{scope}.step.open_configuration.description"
        rendered = strings[key].format(**result["description_placeholders"])
        assert f"](/huawei-smartlogger-config?flow_id={flow_id})" in rendered
        assert "SmartLogger and Grid meter" in rendered
        assert "Save both tabs" in rendered
        assert len(hass.config_entries.async_entries(DOMAIN)) == (scope == "options")
        if scope == "options":
            assert existing.options == {"variables": [POWER]}
        manager.async_abort(flow_id)


async def test_two_tabs_meter_address_and_all_44_records_save(hass, hass_ws_client):
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        flow_id = await start_flow(hass)
        client = await hass_ws_client(hass)
        result = await command(client, 1, flow_id)
        assert result["success"]
        state = result["result"]
        assert {r["tab"] for r in state["rows"]} == {"smartlogger", "grid_meter"}
        assert not state["grid_meter_enabled"]
        assert not any(r["selectable"] for r in state["rows"] if r["tab"] == "grid_meter")
        result = await command(client, 2, flow_id, "read", grid_meter_enabled=True,
                               grid_meter_unit_id=11, variables=[POWER])
        assert result["success"]
        state = result["result"]
        meter = [r for r in state["rows"] if r["tab"] == "grid_meter" and r["address"] < 65521]
        assert len(meter) == 44
        assert all(r["selectable"] and r["unit_id"] == 11 for r in meter)
        assert [r["address"] for r in meter] == sorted(r["address"] for r in meter)
        assert next(r for r in meter if r["address"] == 32341)["value"] == 12.5
        assert all(next(r for r in meter if r["address"] == address)["selectable"]
                   for address in (32282, 32285, 32289, 32291))
        with patch("custom_components.huawei_smartlogger.async_setup_entry", new=AsyncMock(return_value=True)):
            result = await command(client, 3, flow_id, "save", variables=[POWER, METER_TOTAL])
            await hass.async_block_till_done()
        assert result["success"] and result["result"]["saved"]
        entries = hass.config_entries.async_entries(DOMAIN)
        assert len(entries) == 1
        assert entries[0].data["devices"] == "meter:11"
        assert entries[0].options["variables"] == [POWER, METER_TOTAL]
        assert flow_id not in hass.data[DOMAIN]["configuration_flows"]


async def test_options_changes_meter_without_affecting_other_connection(hass, hass_ws_client):
    first = MockConfigEntry(domain=DOMAIN, title="A", data=dict(name="A", host="a", unit_id=0, devices="meter:1"),
                            options={"variables": [POWER, "meter:1:32341"]}, unique_id="a:502:0")
    first.add_to_hass(hass)
    second = MockConfigEntry(domain=DOMAIN, title="B", data=dict(name="B", host="b", unit_id=0, devices="meter:1"),
                             options={"variables": ["meter:1:32341"]}, unique_id="b:502:0")
    second.add_to_hass(hass)
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        result = await hass.config_entries.options.async_init(first.entry_id)
        for _ in range(6):
            if result["type"] == "form" and result["step_id"] == "open_configuration":
                break
            await hass.async_block_till_done()
            result = await hass.config_entries.options.async_configure(result["flow_id"])
        flow_id = result["flow_id"]
        client = await hass_ws_client(hass)
        result = await command(client, 1, flow_id, "read", grid_meter_enabled=True,
                               grid_meter_unit_id=11, variables=[POWER, "meter:1:32341"])
        assert result["success"]
        assert result["result"]["selected"] == [POWER]
        result = await command(client, 2, flow_id, "save", variables=[METER_TOTAL])
        assert result["success"]
        await hass.async_block_till_done()
    assert first.options == {"variables": [METER_TOTAL], "devices": "meter:11"}
    assert first.data["devices"] == "meter:1"  # Existing entry data is unchanged by options.
    assert second.options == {"variables": ["meter:1:32341"]}
    assert second.data["devices"] == "meter:1"


async def test_closed_dialog_preserves_draft_until_explicit_cancel(hass, hass_ws_client):
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        flow_id = await start_flow(hass)
    hass.config_entries.flow.async_abort(flow_id)
    client = await hass_ws_client(hass)
    result = await command(client, 1, flow_id)
    assert result["success"]
    assert not hass.config_entries.async_entries(DOMAIN)
    result = await command(client, 2, flow_id, "discard")
    assert result["success"] and result["result"]["discarded"]
    result = await command(client, 3, flow_id)
    assert not result["success"]
    assert result["error"]["code"] == "not_found"
    result = await command(client, 4, "unrelated-flow")
    assert not result["success"]


async def test_read_only_user_cannot_access_configuration(hass, hass_ws_client, hass_read_only_user):
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        flow_id = await start_flow(hass)
    refresh_token = await hass.auth.async_create_refresh_token(hass_read_only_user, client_id="https://test.example/")
    access_token = hass.auth.async_create_access_token(refresh_token)
    client = await hass_ws_client(hass, access_token)
    result = await command(client, 1, flow_id)
    assert not result["success"]
    assert result["error"]["code"] == "unauthorized"
    hass.config_entries.flow.async_abort(flow_id)


async def test_invalid_meter_and_unknown_selected_variable_are_rejected(hass, hass_ws_client):
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        flow_id = await start_flow(hass)
        client = await hass_ws_client(hass)
        result = await command(client, 1, flow_id, "read", grid_meter_enabled=True, grid_meter_unit_id=0)
        assert not result["success"]
        result = await command(client, 2, flow_id, "save", variables=["meter:99:99999"])
        assert not result["success"]
        assert result["error"]["code"] == "invalid_settings"
        assert not hass.config_entries.async_entries(DOMAIN)
    hass.config_entries.flow.async_abort(flow_id)


@pytest.mark.parametrize("mode", ["setup", "options", "reconfigure"])
async def test_read_and_save_after_original_dialog_flow_removed(hass, hass_ws_client, mode):
    """Reproduce navigation closing HA's dialog before the panel opens."""
    original = None
    if mode != "setup":
        original = MockConfigEntry(domain=DOMAIN, title="Original", data=dict(
            name="Original", host="original", port=502, unit_id=0, devices=""),
            options={"variables": [POWER]}, unique_id="original:502:0")
        original.add_to_hass(hass)
    other = MockConfigEntry(domain=DOMAIN, title="Other", data=dict(
        name="Other", host="other", port=502, unit_id=0, devices="meter:1"),
        options={"variables": ["meter:1:32341"]}, unique_id="other:502:0")
    other.add_to_hass(hass)
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings):
        manager = hass.config_entries.flow
        if mode == "setup":
            flow_id = await start_flow(hass)
        else:
            if mode == "options":
                manager = hass.config_entries.options
                result = await manager.async_init(original.entry_id)
            else:
                result = await manager.async_init(DOMAIN, context={
                    "source": "reconfigure", "entry_id": original.entry_id})
                result = await manager.async_configure(result["flow_id"], dict(
                    name="Changed", host="changed", port=502, unit_id=0, timeout=1,
                    retries=0, request_delay=0, poll_interval=30, devices=""))
            for _ in range(6):
                if result["type"] == "form" and result["step_id"] == "open_configuration":
                    break
                await hass.async_block_till_done()
                result = await manager.async_configure(result["flow_id"])
            assert result["step_id"] == "open_configuration"
            flow_id = result["flow_id"]
        manager.async_abort(flow_id)
        assert not any(flow["flow_id"] == flow_id for flow in manager.async_progress())
        client = await hass_ws_client(hass)
        result = await command(client, 1, flow_id)
        assert result["success"]
        result = await command(client, 2, flow_id, "read", grid_meter_enabled=True,
                               grid_meter_unit_id=11, variables=[POWER])
        assert result["success"]
        assert next(row for row in result["result"]["rows"] if row["key"] == METER_TOTAL)["value"] == 12.5
        with patch("custom_components.huawei_smartlogger.async_setup_entry", new=AsyncMock(return_value=True)):
            result = await command(client, 3, flow_id, "save", variables=[POWER, METER_TOTAL])
            await hass.async_block_till_done()
        assert result["success"] and result["result"]["saved"]
        entries = [entry for entry in hass.config_entries.async_entries(DOMAIN) if entry.entry_id != other.entry_id]
        assert len(entries) == 1
        saved = entries[0]
        assert saved.options["variables"] == [POWER, METER_TOTAL]
        if mode == "options":
            assert saved.entry_id == original.entry_id
            assert saved.options["devices"] == "meter:11"
            assert saved.data["host"] == "original"
        else:
            assert saved.data["devices"] == "meter:11"
            assert saved.data["host"] == ("changed" if mode == "reconfigure" else "plant-a")
        assert other.options == {"variables": ["meter:1:32341"]}
        result = await command(client, 4, flow_id, "save", variables=[POWER])
        assert not result["success"] and result["error"]["code"] == "not_found"


async def test_unused_draft_expires_without_saving(hass, hass_ws_client):
    with patch("custom_components.huawei_smartlogger.gateway.Gateway.snapshot", new=readings), \
            patch("custom_components.huawei_smartlogger.panel.SESSION_TIMEOUT", 0.02):
        flow_id = await start_flow(hass)
        hass.config_entries.flow.async_abort(flow_id)
        await asyncio.sleep(0.05)
    client = await hass_ws_client(hass)
    result = await command(client, 1, flow_id)
    assert not result["success"] and result["error"]["code"] == "not_found"
    assert not hass.config_entries.async_entries(DOMAIN)
