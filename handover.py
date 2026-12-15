"""Create an equipment handover readiness report from a local inspection record."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import sys

KEY = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}")
MAX_BYTES = 256 * 1024


def fields(value, required, where):
    if not isinstance(value, dict) or value.keys() != required:
        raise ValueError(f"{where} needs exactly: {', '.join(sorted(required))}")


def plain(value, where, size=200):
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= size or any(ord(c) < 32 for c in value):
        raise ValueError(f"{where} must have 1–{size} printable characters")
    value.encode("utf-8")
    return value.strip()


def validate(value):
    fields(value, {"asset_id","inspection_date","condition","accessories","checks","findings"}, "Record")
    if not KEY.fullmatch(plain(value["asset_id"], "Asset ID", 64)):
        raise ValueError("Asset ID contains invalid characters")
    inspected = plain(value["inspection_date"], "Inspection date", 10)
    if date.fromisoformat(inspected).isoformat() != inspected:
        raise ValueError("Inspection date must be YYYY-MM-DD")
    if value["condition"] not in ("good","fair","damaged","unknown"):
        raise ValueError("Condition must be good, fair, damaged, or unknown")
    for section in ("accessories","checks","findings"):
        if not isinstance(value[section], list) or len(value[section]) > 80:
            raise ValueError(f"{section} must be an array of at most 80 items")
    if not value["checks"]:
        raise ValueError("At least one inspection check is required")
    for topic in ("accessories","checks"):
        names = set()
        for row in value[topic]:
            wanted = {"name","expected","present"} if topic == "accessories" else {"name","required","status"}
            fields(row,wanted,topic)
            name = plain(row["name"], f"{topic} name", 80).casefold()
            if name in names:
                raise ValueError(f"Duplicate entry in {topic}")
            names.add(name)
            if topic == "accessories" and any(type(row[k]) is not int or not 0 <= row[k] <= 99
                                              for k in ("expected","present")):
                raise ValueError("Accessory counts must be integers between 0 and 99")
            if topic == "checks" and (type(row["required"]) is not bool or row["status"] not in
                                      ("passed","failed","not_run")):
                raise ValueError("Check requires a boolean required flag and a valid status")
    for row in value["findings"]:
        fields(row,{"severity","note"},"finding")
        if row["severity"] not in ("cosmetic","blocking"):
            raise ValueError("Finding severity must be cosmetic or blocking")
        plain(row["note"], "Finding note", 400)
    return value


def no_duplicate_keys(pairs):
    output = {}
    for key, value in pairs:
        if key in output:
            raise ValueError("Duplicate JSON key")
        output[key] = value
    return output


def read(path):
    with path.open("rb") as handle:
        data = handle.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError("Input exceeds 256 KiB")
    return validate(json.loads(data.decode("utf-8"), object_pairs_hook=no_duplicate_keys))


def report(record):
    blockers, warnings = [], []
    accessories = sorted(record["accessories"], key=lambda item: item["name"].casefold())
    checks = sorted(record["checks"], key=lambda item: item["name"].casefold())
    for item in accessories:
        if item["present"] < item["expected"]:
            need = item["expected"] - item["present"]
            blockers.append(f"Collect {need} × {item['name']}")
        elif item["present"] > item["expected"]:
            warnings.append(f"Confirm extra equipment: {item['name']}")
    for item in checks:
        if item["status"] != "passed":
            destination = blockers if item["required"] else warnings
            destination.append(f"{item['name']}: {item['status'].replace('_', ' ')}")
    condition = record["condition"]
    if condition in {"damaged","unknown"}:
        blockers.append(f"Disposition needed for device condition: {condition}")
    for item in record["findings"]:
        (blockers if item["severity"] == "blocking" else warnings).append(item["note"])
    return {"asset_id":record["asset_id"], "inspection_date":record["inspection_date"],
            "condition":condition, "ready_for_handover":not blockers,
            "blockers":blockers, "warnings":warnings, "accessories":accessories, "checks":checks}


def text_report(result):
    state = "READY FOR REVIEW" if result["ready_for_handover"] else "HOLD"
    lines = [f"Laptop handover: {result['asset_id']}", f"Inspection: {result['inspection_date']}",
             f"Condition: {result['condition']}", f"Status: {state}", "", "Accessories"]
    lines += [f"- {r['name']}: {r['present']}/{r['expected']}" for r in result["accessories"]]
    lines += ["", "Checks"] + [f"- {r['name']}: {r['status']} ({'required' if r['required'] else 'optional'})"
                              for r in result["checks"]]
    for label, field in (("Blockers","blockers"),("Warnings","warnings")):
        lines += ["", label] + (["- " + x for x in result[field]] or ["- None"])
    lines += ["", "This readiness report is not a release or signed receipt."]
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("--format", choices=("text","json"), default="text")
    args = parser.parse_args(argv)
    try:
        result = report(read(args.input))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"laptop-handover: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=True) if args.format == "json"
          else text_report(result))
    return 0 if result["ready_for_handover"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
