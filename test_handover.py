import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parent
EXAMPLE = ROOT / "inspection.json"


def cli(input, *args):
    return subprocess.run([sys.executable,str(ROOT / "handover.py"),str(input),*args],
                          capture_output=True,text=True,timeout=10)


class HandoverTests(unittest.TestCase):
    def test_example_reports_hold_with_reasons(self):
        result = cli(EXAMPLE,"--format","json")
        self.assertEqual(result.returncode,1,result.stderr)
        payload = json.loads(result.stdout)
        self.assertFalse(payload["ready_for_handover"])
        self.assertEqual(payload["blockers"],["Collect 1 × USB-C charger","Disk encryption confirmed: not run"])
        self.assertIn("Small scuff on the lid",payload["warnings"])

    def test_actual_ready_and_text_output(self):
        with TemporaryDirectory() as temp:
            record = json.loads(EXAMPLE.read_text())
            record["accessories"][0]["present"] = 1
            record["checks"][1]["status"] = "passed"
            path = Path(temp)/"ready.json"
            path.write_text(json.dumps(record))
            result = cli(path)
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn("READY FOR REVIEW",result.stdout)
            self.assertIn("not a release or signed receipt",result.stdout)

    def test_duplicate_and_boolean_count_rejected(self):
        with TemporaryDirectory() as temp:
            path = Path(temp)/"bad.json"
            for duplicate in (True,False):
                record = json.loads(EXAMPLE.read_text())
                if duplicate:
                    record["accessories"].append(record["accessories"][0])
                else:
                    record["accessories"][0]["expected"] = True
                path.write_text(json.dumps(record))
                self.assertEqual(cli(path).returncode,2)

    def test_damaged_remains_a_hold(self):
        with TemporaryDirectory() as temp:
            record = json.loads(EXAMPLE.read_text())
            record["condition"] = "damaged"
            record["accessories"][0]["present"] = 1
            record["checks"][1]["status"] = "passed"
            path = Path(temp)/"damaged.json"
            path.write_text(json.dumps(record))
            result = cli(path,"--format","json")
            self.assertEqual(result.returncode,1,result.stderr)
            self.assertEqual(json.loads(result.stdout)["blockers"],
                             ["Disposition needed for device condition: damaged"])
