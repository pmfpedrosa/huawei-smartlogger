"""Power-meter coverage and numeric ordering pinned to manual section 2.4."""

import unittest

from load_core import load

catalog = load("catalog")
configuration = load("configuration")

# Table 2-5, printed pages 20–22, Huawei Issue 37. (address, type, unit, gain, count)
METER_RECORDS = [
    (32260, "U32", "V", 100, 2), (32262, "U32", "V", 100, 2), (32264, "U32", "V", 100, 2),
    (32266, "U32", "V", 100, 2), (32268, "U32", "V", 100, 2), (32270, "U32", "V", 100, 2),
    (32272, "I32", "A", 10, 2), (32274, "I32", "A", 10, 2), (32276, "I32", "A", 10, 2),
    (32278, "I32", "kW", 1000, 2), (32280, "I32", "kvar", 1000, 2),
    (32282, "I32", "kWh", 10, 2), (32284, "I16", None, 1000, 1),
    (32285, "I32", "kvarh", 10, 2), (32287, "I32", "kVA", 1000, 2),
    (32289, "I32", "kWh", 100, 2), (32291, "I32", "kvarh", 100, 2),
    *((address, "I32", "kWh", 100, 2) for address in range(32299, 32314, 2)),
    *((address, "I32", None, 1000, 2) for address in range(32315, 32334, 2)),
    *((address, "I32", "kW", 1000, 2) for address in (32335, 32337, 32339)),
    (32341, "I64", "kWh", 100, 4), (32345, "I64", "kvarh", 100, 4),
    (32349, "I64", "kWh", 100, 4), (32353, "I64", "kvarh", 100, 4),
    (32357, "I64", "kWh", 100, 4), (32361, "I64", "kvarh", 100, 4),
]


class ConfigurationTests(unittest.TestCase):
    def test_all_44_records_match_manual_and_are_selectable(self):
        variables = [v for v in catalog.build_catalog(0, "meter:1") if v.group == "meter" and v.address < 65521]
        actual = [(v.address, v.datatype, v.unit, v.gain, v.count) for v in variables]
        self.assertEqual(len(actual), 44)
        self.assertEqual(actual, METER_RECORDS)
        self.assertTrue(all(v.selectable for v in variables))
        for address in (32282, 32285, 32289, 32291):
            self.assertTrue(next(v for v in variables if v.address == address).selectable)

    def test_two_tabs_are_numerically_sorted(self):
        rows = configuration.configuration_rows(dict(unit_id=0, devices="meter:1,emi:2"), {})
        for tab in ("smartlogger", "grid_meter"):
            addresses = [r["address"] for r in rows if r["tab"] == tab]
            self.assertEqual(addresses, sorted(addresses))
        self.assertEqual(len([r for r in rows if r["tab"] == "grid_meter"]), 49)

    def test_grid_tab_is_visible_before_meter_enabled(self):
        rows = configuration.configuration_rows(dict(unit_id=0, devices=""), {})
        grid = [row for row in rows if row["tab"] == "grid_meter"]
        self.assertEqual(len(grid), 49)
        self.assertTrue(all(not row["selectable"] for row in grid))
        self.assertIn(32341, [row["address"] for row in grid])

    def test_explicit_meter_address_preserves_other_targets(self):
        settings = dict(host="logger", unit_id=0, devices="meter:1,emi:2,meter:3")
        changed = configuration.with_grid_meter(settings, True, 11)
        self.assertEqual(changed["devices"], "meter:11,emi:2,meter:3")
        self.assertEqual(settings["devices"], "meter:1,emi:2,meter:3")
        self.assertEqual(configuration.with_grid_meter(changed, False, 11)["devices"], "emi:2")
        with self.assertRaises(ValueError):
            configuration.with_grid_meter(settings, True, 2)

    def test_options_meter_changes_do_not_require_entry_data_mutation(self):
        data = dict(unit_id=0, devices="meter:1")
        actual = configuration.entry_settings(data, {"devices": "meter:11"})
        self.assertEqual(actual["devices"], "meter:11")
        self.assertEqual(data["devices"], "meter:1")
