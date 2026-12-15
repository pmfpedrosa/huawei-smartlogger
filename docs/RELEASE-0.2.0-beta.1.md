# Huawei SmartLogger 0.2.0-beta.1

Setup and Configure now open a Home Assistant configuration screen with two tabs:
**SmartLogger** and **Grid meter**. Registers are displayed in ascending numeric order
with checkboxes, address, name, data type, unit, current reading and unit ID.

On Grid meter, enable the meter, enter its Modbus address and choose **Apply & read meter**.
Select **Total active electricity (32341)** or any other required records, then
**Save both tabs**. The selection can be reopened and edited later through Configure.

All **44 records from section 2.4 / Table 2-5 of Huawei Issue 37** are now selectable,
including the four legacy counters labelled Reserved. Records 16–25 retain the
manual's DL/T 645 qualification. The five public device records are also available.
Actual availability depends on the meter; unsupported values show their read error.

Existing connection settings, entity identities and selections are preserved.
Changing a meter address updates only that configuration entry. Another logger's
meter settings, selected entities and readings are independent. Meter read failures
during the configuration scan do not erase successful logger readings.

The configuration screen requires a Home Assistant administrator. Cancelled or
completed setup sessions cannot be used to change settings. No selections or meter
address changes are persisted until **Save both tabs**.

The portable Windows emulator source is updated to 0.1.1 to serve the four additional
legacy counters. Its default profile now serves 149 variables.

Install/update through HACS with beta versions enabled, restart Home Assistant,
then open the relevant connection's **Configure** button. No live hardware is required
when using the emulator; physical meter compatibility still requires commissioning.
