"""Admin-only tabbed configuration panel and draft-flow API."""

from pathlib import Path

try:
    import probatio as vol
except ImportError:
    import voluptuous as vol

from homeassistant.components import panel_custom, websocket_api
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import EVENT_HOMEASSISTANT_STOP
from homeassistant.core import callback

from .const import DOMAIN

PANEL_PATH = "huawei-smartlogger-config"
STATIC_URL = "/huawei_smartlogger_frontend"
SESSION_TIMEOUT = 30 * 60


async def async_setup_panel(hass):
    runtime = hass.data.setdefault(DOMAIN, {})
    if runtime.get("panel_registered"):
        return
    await hass.http.async_register_static_paths([
        StaticPathConfig(STATIC_URL, str(Path(__file__).parent / "frontend"), False),
    ])
    websocket_api.async_register_command(hass, configuration_command)
    await panel_custom.async_register_panel(
        hass, frontend_url_path=PANEL_PATH, webcomponent_name="huawei-smartlogger-config",
        module_url=f"{STATIC_URL}/configuration.js?v=0.2.0-beta.3", require_admin=True,
        embed_iframe=False,
    )
    runtime["panel_registered"] = True

    @callback
    def cleanup_sessions(_event):
        for flow in list(runtime.get("configuration_flows", {}).values()):
            unregister_flow(hass, flow)

    hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STOP, cleanup_sessions)


@callback
def register_flow(hass, flow):
    """Keep the panel draft independently of the native dialog's lifecycle."""
    runtime = hass.data.setdefault(DOMAIN, {})
    runtime.setdefault("configuration_flows", {})[flow.flow_id] = flow
    touch_flow(hass, flow)


@callback
def touch_flow(hass, flow):
    if handle := getattr(flow, "_panel_expiry_handle", None):
        handle.cancel()
    flow._panel_expiry_handle = hass.loop.call_later(SESSION_TIMEOUT, expire_flow, hass, flow)


@callback
def expire_flow(hass, flow):
    if getattr(flow, "_panel_busy", False):
        touch_flow(hass, flow)
    else:
        flow._discard_panel()


@callback
def unregister_flow(hass, flow):
    hass.data.get(DOMAIN, {}).get("configuration_flows", {}).pop(flow.flow_id, None)
    if handle := getattr(flow, "_panel_expiry_handle", None):
        handle.cancel()
        flow._panel_expiry_handle = None


@websocket_api.websocket_command({
    vol.Required("type"): f"{DOMAIN}/configuration",
    vol.Required("flow_id"): str,
    vol.Optional("action", default="get"): vol.In(("get", "read", "save", "discard")),
    vol.Optional("variables"): [str],
    vol.Optional("grid_meter_enabled"): bool,
    vol.Optional("grid_meter_unit_id"): vol.All(vol.Coerce(int), vol.Range(min=1, max=247)),
})
@websocket_api.require_admin
@websocket_api.async_response
async def configuration_command(hass, connection, msg):
    flow = hass.data.get(DOMAIN, {}).get("configuration_flows", {}).get(msg["flow_id"])
    if flow is None:
        connection.send_error(msg["id"], "not_found", "This configuration session has ended. Open Configure again.")
        return
    if getattr(flow, "_panel_busy", False):
        connection.send_error(msg["id"], "busy", "A read or save is already running. Please wait.")
        return
    try:
        flow._panel_busy = True
        touch_flow(hass, flow)
        result = await flow.async_panel_action(msg)
    except ValueError as err:
        connection.send_error(msg["id"], "invalid_settings", str(err))
    else:
        connection.send_result(msg["id"], result)
    finally:
        flow._panel_busy = False
        if msg["flow_id"] in hass.data.get(DOMAIN, {}).get("configuration_flows", {}):
            touch_flow(hass, flow)
