"""Synthetic, offline contract checks. Run python -B -m unittest discover -s tests -v."""
import csv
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
        self.assertEqual(rows[23]["PCB_net"], "VEH_12V")
        self.assertEqual(rows[23]["T85N_GNSS_loom"], "Open")

    def test_vehicle_branch_service_isolation(self):
        rows = read_csv("obd-pancake/Connection-states.csv")
        self.assertEqual([int(r["T85L_cavity"]) for r in rows], list(range(1, 17)))
        for row in rows:
            for name in ("Mode_B_manufacturer_service_T85L", "Mode_C_Ethernet_service_T85L", "Fault_misinsert_or_unpowered"):
                self.assertEqual(row[name], "Open")
        self.assertEqual(rows[12]["Mode_A_normal_passive"], "Open")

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
