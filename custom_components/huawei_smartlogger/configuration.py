"""Pure helpers for the tabbed configuration screen and legacy entry settings."""

from .catalog import build_catalog, parse_devices


def entry_settings(data, options):
    settings = dict(data)
    if "devices" in options:
        settings["devices"] = options["devices"]
    return settings


def grid_meter_settings(settings):
    devices = parse_devices(settings.get("devices", ""))
    meters = [unit for group, unit in devices if group == "meter"]
    used = {settings.get("unit_id", 0), *(unit for _, unit in devices)}
    default = next((unit for unit in range(1, 248) if unit not in used), 1)
    return bool(meters), meters[0] if meters else default


def with_grid_meter(settings, enabled, unit):
    """Edit the primary meter while retaining other explicitly configured targets."""
    if not isinstance(enabled, bool) or isinstance(unit, bool) or not isinstance(unit, int) or not 1 <= unit <= 247:
        raise ValueError("The grid meter address must be an integer between 1 and 247")
    devices = parse_devices(settings.get("devices", ""))
    old_meters = [number for group, number in devices if group == "meter"]
    if not enabled:
        devices = [(group, number) for group, number in devices if group != "meter"]
    elif old_meters:
        first = devices.index(("meter", old_meters[0]))
        devices[first] = ("meter", unit)
    else:
        devices.append(("meter", unit))
    result = dict(settings, devices=",".join(f"{group}:{number}" for group, number in devices))
    build_catalog(result.get("unit_id", 0), result["devices"])
    return result


def configuration_rows(settings, readings):
    """All documented rows, stably sorted by numeric address within each tab."""
    enabled, unit = grid_meter_settings(settings)
    preview_settings = settings if enabled else with_grid_meter(settings, True, unit)
    variables = build_catalog(preview_settings.get("unit_id", 0), preview_settings.get("devices", ""))
    result = []
    for variable in sorted(variables, key=lambda v: (v.address, v.unit_id, v.key)):
        reading = readings.get(variable.key)
        selectable = variable.selectable and (enabled or variable.group != "meter")
        error = reading.error if reading else None
        if variable.access == "WO":
            error = "Write-only command; no current value"
        elif not variable.selectable:
            error = "Reserved register"
        elif variable.group == "meter" and not enabled:
            error = "Enable the grid meter and read its values"
        elif reading is None:
            error = "Not read"
        note = ""
        if variable.group == "meter" and variable.address in (32289, 32291, *range(32299, 32314, 2)):
            note = "Manual: supported only by DL/T 645 power meters"
        result.append(dict(
            key=variable.key, name=variable.name, address=variable.address,
            datatype=variable.datatype, count=variable.count, unit_id=variable.unit_id,
            unit=reading.unit if reading and not reading.error else variable.unit,
            value=reading.value if reading and not reading.error else None,
            error=error, note=note, selectable=selectable,
            tab="grid_meter" if variable.group == "meter" else "smartlogger",
            device="SmartLogger" if variable.group == "logger" else f"{variable.group} {variable.target}",
        ))
    return result
