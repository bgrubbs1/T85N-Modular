"""Synthetic, offline contract checks. Run python -B -m unittest discover -s tests -v."""
import csv
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def read_csv(relative):
    with (ROOT / relative).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

class HardwareContractTests(unittest.TestCase):
    def test_j5_safe_loom(self):
        rows = read_csv("j5-comms/J5-pinout.csv")
        self.assertEqual([int(row["Pin"]) for row in rows], list(range(1, 27)))
        self.assertEqual({int(r["Pin"]) for r in rows if r["T85N_GNSS_loom"] != "Open"}, {15, 20, 25})
        self.assertEqual({int(row["Pin"]): row["PCB_net"] for row in rows
                          if row["T85N_GNSS_loom"] != "Open"},
                         {15: "AUX2_RX", 20: "VEH_5V", 25: "GND"})
        self.assertEqual(rows[23]["PCB_net"], "VEH_12V")
        self.assertEqual(rows[23]["T85N_GNSS_loom"], "Open")

    def test_vehicle_branch_service_isolation(self):
        rows = read_csv("obd-pancake/Connection-states.csv")
        self.assertEqual([int(r["T85L_cavity"]) for r in rows], list(range(1, 17)))
        for row in rows:
            for name in ("Mode_B_manufacturer_service_T85L", "Mode_C_Ethernet_service_T85L", "Fault_misinsert_or_unpowered"):
                self.assertEqual(row[name], "Open")
        self.assertEqual(rows[12]["Mode_A_normal_passive"], "Open")

    def test_normal_passive_dock_preserves_existing_protection(self):
        rows = read_csv("obd-pancake/Connection-states.csv")
        ordinary = {int(row["T85L_cavity"]) for row in rows
                    if row["Mode_A_normal_passive"] == "Pass-through"}
        self.assertEqual(ordinary, {1, 2, 3, 4, 5, 6, 7, 10, 11, 14, 15})
        self.assertEqual(rows[15]["Mode_A_normal_passive"], "Pass-through with original protection")
        self.assertEqual({int(row["T85L_cavity"]) for row in rows
                          if row["Mode_A_normal_passive"] == "Open"}, {8, 9, 12, 13})

    def test_dock_failure_requirements_are_complete(self):
        rows = read_csv("obd-pancake/Failure-modes.csv")
        self.assertEqual({row["Fault"] for row in rows},
                         {"Relay contact weld or stuck selection", "Brownout or reset",
                          "Host software hang", "Mis-keyed accessory",
                          "Backfeed from external supply", "Vehicle load/transient"})
        for row in rows:
            self.assertTrue(row["Safe requirement"].strip())
            self.assertTrue(row["Physical verification before deployment"].strip())

    def test_enclosure_geometry_contract(self):
        geometry = json.loads((ROOT / "enclosure/geometry.json").read_text(encoding="utf-8"))
        self.assertEqual(set(geometry), {"T85N-Lower", "T85N-Lid", "T85N-Comms-Tray"})
        for data in geometry.values():
            self.assertEqual(data["solid_count"], 1)
            self.assertGreater(data["volume_mm3"], 0)
        self.assertEqual(geometry["T85N-Lower"]["bounds_mm"][:2], [93.7, 88.3])
        self.assertEqual(geometry["T85N-Lid"]["bounds_mm"][:2], [93.7, 88.3])
        self.assertEqual(geometry["T85N-Comms-Tray"]["bounds_mm"][:2], [60.0, 46.0])

    def test_estimate_arithmetic(self):
        rows = read_csv("j5-comms/Budget.csv")
        for field in ("Low_USD", "High_USD"):
            self.assertEqual(sum(int(r[field]) for r in rows[:5]), int(rows[5][field]))
            self.assertEqual(sum(int(r[field]) for r in rows[6:8]), int(rows[8][field]))
        rows = read_csv("obd-pancake/Budget.csv")
        for field in ("Low_USD", "High_USD"):
            self.assertEqual(sum(int(r[field]) for r in rows[:4]), int(rows[4][field]))

if __name__ == "__main__":
    unittest.main()
