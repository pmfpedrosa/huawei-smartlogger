"""Connection setup, register snapshots and later entity selection."""

try:
    import probatio as vol
except ImportError:  # Home Assistant releases before the schema-library rename.
    import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers import selector
from homeassistant.setup import async_setup_component

from .catalog import build_catalog
from .const import CONF_VARIABLES, DOMAIN
from .gateway import Gateway, Reading
from .modbus import ModbusError
from .configuration import configuration_rows, entry_settings, grid_meter_settings, with_grid_meter
from .panel import PANEL_PATH, register_flow, unregister_flow


def connection_schema(defaults):
    return vol.Schema({
        vol.Required("name", default=defaults.get("name", "SmartLogger")): str,
        vol.Required("host", default=defaults.get("host", "")): str,
        vol.Required("port", default=defaults.get("port", 502)): vol.All(vol.Coerce(int), vol.Range(min=1, max=65535)),
        vol.Required("unit_id", default=defaults.get("unit_id", 0)): vol.All(vol.Coerce(int), vol.Range(min=0, max=247)),
        vol.Required("timeout", default=defaults.get("timeout", 5)): vol.All(vol.Coerce(float), vol.Range(min=1, max=60)),
        vol.Required("retries", default=defaults.get("retries", 1)): vol.All(vol.Coerce(int), vol.Range(min=0, max=3)),
        vol.Required("request_delay", default=defaults.get("request_delay", 0.05)): vol.All(vol.Coerce(float), vol.Range(min=0, max=5)),
        vol.Required("poll_interval", default=defaults.get("poll_interval", 30)): vol.All(vol.Coerce(int), vol.Range(min=5, max=3600)),
        vol.Optional("devices", default=defaults.get("devices", "")): selector.TextSelector(
            selector.TextSelectorConfig(multiline=True)),
    })


def endpoint(settings):
    return f"{settings['host'].strip().lower()}:{settings['port']}:{settings['unit_id']}"


class VariableSelection:
    """Reusable progress and selection UI for setup and options."""

    _scan_task = None
    _scan_error = None
    _readings = None
    _selected = None
    _settings = None
    _panel_save_requested = False

    async def _read_catalog(self):
        gateway = None
        temporary = True
        if isinstance(self, SmartLoggerOptionsFlow):
            coordinator = getattr(self.config_entry, "runtime_data", None)
            if coordinator is not None:
                gateway = coordinator.gateway
                temporary = False
        if gateway is None:
            gateway = Gateway(self._settings)
        try:
            self._readings = {}
            targets = sorted({(v.group, v.target) for v in self._catalog})
            for group, target in targets:
                variables = [v for v in self._catalog if (v.group, v.target) == (group, target)]
                try:
                    self._readings.update(await gateway.snapshot(variables))
                except ModbusError:
                    self._readings.update({v.key: Reading(None, v.unit, "Connection failed")
                                           for v in variables if v.selectable})
            main_readings = [r for v in self._catalog if v.group == "logger" and v.selectable
                             and (r := self._readings.get(v.key)) is not None]
            self._scan_error = None if any(r.error is None for r in main_readings) else "no_registers"
        except ModbusError:
            self._scan_error = "cannot_connect"
            self._readings = {v.key: Reading(None, v.unit, "Connection failed")
                              for v in self._catalog if v.selectable}
        finally:
            if temporary:
                await gateway.close()

    async def async_step_scan(self, user_input=None):
        starting = self._scan_task is None
        if starting:
            self._scan_task = self.hass.async_create_task(self._read_catalog())
        # Always enter progress once, even if an eager task finishes immediately.
        # Otherwise HA can forward the preceding form's input into the next step.
        if starting or not self._scan_task.done():
            return self.async_show_progress(step_id="scan", progress_action="reading_registers",
                                            progress_task=self._scan_task)
        # Propagate unexpected programmer errors rather than hiding them as network errors.
        self._scan_task.result()
        self._scan_task = None
        if self._scan_error and not isinstance(self, SmartLoggerOptionsFlow):
            next_step = "reconfigure" if self.source == "reconfigure" else "user"
        else:
            next_step = "open_configuration"
        return self.async_show_progress_done(next_step_id=next_step)

    async def async_step_open_configuration(self, user_input=None):
        if not self.hass.data.get(DOMAIN, {}).get("panel_registered"):
            if not await async_setup_component(self.hass, DOMAIN, {}):
                return self.async_abort(reason="panel_unavailable")
        self._panel_mode = ("options" if isinstance(self, SmartLoggerOptionsFlow)
                            else "reconfigure" if self.source == "reconfigure" else "setup")
        self._panel_entry_id = (self.config_entry.entry_id if self._panel_mode == "options"
                                else self.context.get("entry_id"))
        register_flow(self.hass, self)
        # A regular form renders Markdown links in both setup and options flows.
        # Options external steps omit their descriptions, and automatic popup
        # opening is unreliable. Use a new translation key after the old form.
        return self.async_show_form(
            step_id="open_configuration", data_schema=vol.Schema({}),
            description_placeholders={"name": self._settings.get("name", "SmartLogger"),
                                      "configuration_url": f"/{PANEL_PATH}?flow_id={self.flow_id}"},
        )

    def _validate_selection(self, selection):
        allowed = {v.key for v in self._catalog if v.selectable}
        if not isinstance(selection, list) or not all(isinstance(k, str) for k in selection) or not set(selection) <= allowed:
            raise ValueError("Select only readable variables from this configuration")
        return list(dict.fromkeys(selection))

    def panel_state(self):
        enabled, unit = grid_meter_settings(self._settings)
        allowed = {v.key for v in self._catalog if v.selectable}
        return dict(name=self._settings.get("name", "SmartLogger"),
                    grid_meter_enabled=enabled, grid_meter_unit_id=unit,
                    selected=[key for key in (self._selected or []) if key in allowed],
                    rows=configuration_rows(self._settings, self._readings or {}))

    async def async_panel_action(self, message):
        action = message.get("action", "get")
        if action == "get":
            return self.panel_state()
        selection = self._validate_selection(message.get(CONF_VARIABLES, list(self._selected or [])))
        if action == "read":
            enabled, unit = grid_meter_settings(self._settings)
            settings = with_grid_meter(self._settings, message.get("grid_meter_enabled", enabled),
                                       message.get("grid_meter_unit_id", unit))
            variables = build_catalog(settings.get("unit_id", 0), settings.get("devices", ""))
            allowed = {v.key for v in variables if v.selectable}
            self._settings, self._catalog = settings, variables
            self._selected = [key for key in selection if key in allowed]
            await self._read_catalog()
            return self.panel_state()
        if action == "save":
            self._selected = selection
            self._panel_save_requested = True
            try:
                # Navigation may have aborted the original native flow. Finish
                # through a fresh managed flow using the retained server draft.
                result = await self.hass.config_entries.flow.async_init(
                    DOMAIN, context={"source": "user"}, data={"panel_session": self.flow_id})
            finally:
                self._panel_save_requested = False
            if result["type"] != "create_entry" and not (
                result["type"] == "abort" and result["reason"] in ("options_successful", "reconfigure_successful")
            ):
                raise ValueError(f"Configuration could not be saved: {result.get('reason', 'unknown error')}")
            self._discard_panel()
            return {"saved": True}
        if action == "discard":
            self._discard_panel()
            return {"discarded": True}
        raise ValueError("Unknown configuration action")

    def _discard_panel(self):
        unregister_flow(self.hass, self)
        manager = self.hass.config_entries.options if isinstance(self, SmartLoggerOptionsFlow) else self.hass.config_entries.flow
        if any(flow["flow_id"] == self.flow_id for flow in manager.async_progress()):
            manager.async_abort(self.flow_id)

    @callback
    def async_remove(self):
        """Native dialog closure must not destroy an open panel's draft.

        The panel owns cleanup on save/discard or after 30 minutes of inactivity.
        """


class SmartLoggerConfigFlow(VariableSelection, config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return SmartLoggerOptionsFlow()

    async def async_step_user(self, user_input=None):
        if user_input is not None and "panel_session" in user_input:
            return await self._finish_panel_session(user_input["panel_session"])
        return await self._connection(user_input, "user")

    async def _finish_panel_session(self, session_id):
        draft = self.hass.data.get(DOMAIN, {}).get("configuration_flows", {}).get(session_id)
        if draft is None or not draft._panel_save_requested:
            return self.async_abort(reason="panel_session_expired")
        self._settings = dict(draft._settings)
        selection = draft._validate_selection(list(draft._selected or []))
        if draft._panel_mode in ("options", "reconfigure"):
            entry = self.hass.config_entries.async_get_entry(draft._panel_entry_id)
            if entry is None or entry.domain != DOMAIN:
                return self.async_abort(reason="panel_session_expired")
            if draft._panel_mode == "options":
                self.hass.config_entries.async_update_entry(
                    entry, options={CONF_VARIABLES: selection, "devices": self._settings.get("devices", "")})
                return self.async_abort(reason="options_successful")
            if any(e.entry_id != entry.entry_id and endpoint(dict(e.data)) == endpoint(self._settings)
                   for e in self._async_current_entries()):
                return self.async_abort(reason="already_configured")
            self.hass.config_entries.async_update_entry(
                entry, data=self._settings, options={CONF_VARIABLES: selection},
                title=self._settings["name"], unique_id=endpoint(self._settings))
            return self.async_abort(reason="reconfigure_successful")
        await self.async_set_unique_id(endpoint(self._settings), raise_on_progress=False)
        self._abort_if_unique_id_configured()
        if any(endpoint(dict(e.data)) == endpoint(self._settings) for e in self._async_current_entries()):
            return self.async_abort(reason="already_configured")
        return await self._finish(selection)

    async def async_step_reconfigure(self, user_input=None):
        if self._settings is None:
            entry = self._get_reconfigure_entry()
            self._settings = entry_settings(entry.data, entry.options)
        return await self._connection(user_input, "reconfigure")

    async def _connection(self, user_input, step):
        errors = {"base": self._scan_error} if self._scan_error else {}
        self._scan_error = None
        if user_input is not None:
            settings = dict(user_input)
            settings["host"] = settings["host"].strip().lower()
            settings["name"] = settings["name"].strip()
            self._settings = settings
            try:
                if not settings["host"] or not settings["name"]:
                    raise ValueError("Name and host are required")
                self._catalog = build_catalog(settings["unit_id"], settings.get("devices", ""))
            except ValueError:
                errors["base"] = "invalid_settings"
            else:
                own_id = self._get_reconfigure_entry().entry_id if step == "reconfigure" else None
                if any(e.entry_id != own_id and endpoint(dict(e.data)) == endpoint(settings)
                       for e in self._async_current_entries()):
                    errors["base"] = "already_configured"
                else:
                    await self.async_set_unique_id(endpoint(settings))
                    if step != "reconfigure":
                        self._abort_if_unique_id_configured()
                    self._selected = (list(self._get_reconfigure_entry().options.get(CONF_VARIABLES, []))
                                      if step == "reconfigure" else [])
                    return await self.async_step_scan()
        return self.async_show_form(step_id=step, data_schema=connection_schema(self._settings or {}), errors=errors)

    async def _finish(self, selection):
        if self.source == "reconfigure":
            entry = self._get_reconfigure_entry()
            # Updating data/options together triggers the entry's single reload listener.
            self.hass.config_entries.async_update_entry(
                entry, data=self._settings, options={CONF_VARIABLES: selection},
                title=self._settings["name"], unique_id=endpoint(self._settings),
            )
            return self.async_abort(reason="reconfigure_successful")
        return self.async_create_entry(title=self._settings["name"], data=self._settings,
                                       options={CONF_VARIABLES: selection})


class SmartLoggerOptionsFlow(VariableSelection, config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        self._settings = entry_settings(self.config_entry.data, self.config_entry.options)
        self._catalog = build_catalog(self._settings.get("unit_id", 0), self._settings.get("devices", ""))
        self._selected = list(self.config_entry.options.get(CONF_VARIABLES, []))
        return await self.async_step_scan()

    async def _finish(self, selection):
        return self.async_create_entry(title="", data={CONF_VARIABLES: selection, "devices": self._settings.get("devices", "")})
