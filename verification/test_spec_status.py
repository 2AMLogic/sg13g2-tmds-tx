"""Check that every spec row carries an explicit ratification status.

Section 0 permits exactly one ratified requirement, D1 under DR-0002.
Every other numbered row stays proposed until a decision record cites
its section 6 evidence and updates the allowed status here. No row can
inherit a status from the partial file-level header.
Run standalone: python3 -I test_spec_status.py
"""

import re
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "spec" / "target-spec.md"
RECORD = REPO / "spec" / "decision-records" / "DR-0001-target-spec.md"

D1_RECORD = RECORD.with_name("DR-0002-d1.md")
D1_EVIDENCE = REPO / "verification" / "records" / "20270101-51ca88e.md"
PROPOSED = "**proposed**"
RATIFIED = "**RATIFIED**"

ID_RE = re.compile(r"\b([A-Z])([0-9]+)(?:\s*[-\u2013\u2014]\s*(?:([A-Z])?([0-9]+)))?\b")


def _sections(text):
    """Map heading text -> body, for '## '/'### ' headings."""
    out, name, buf = {}, None, []
    for line in text.splitlines():
        if line.startswith(("## ", "### ")):
            if name is not None:
                out[name] = "\n".join(buf)
            name, buf = line.lstrip("#").strip(), []
        else:
            buf.append(line)
    if name is not None:
        out[name] = "\n".join(buf)
    return out


def _table_rows(body):
    """Data rows of the first markdown table in `body`, as cell lists."""
    rows, seen_header = [], False
    for line in body.splitlines():
        line = line.strip()
        if not line.startswith("|"):
            if rows:
                break
            continue
        # Drop only the outer pipes, so an empty last cell stays a cell.
        cells = [c.strip() for c in line.removeprefix("|").removesuffix("|").split("|")]
        if set("".join(cells)) <= set("-: ") and any(cells):
            seen_header = True
            continue
        if seen_header:
            rows.append(cells)
    return rows


def _ids(cell):
    """Row IDs in a cell, expanding ranges like 'S1-S6' or 'E1-E5'."""
    found = []  # Keep duplicates within a single status line.
    for letter, start, end_letter, end in ID_RE.findall(cell):
        if end and (end_letter or letter) == letter:
            for n in range(int(start), int(end) + 1):
                found.append(f"{letter}{n}")
        else:
            found.append(f"{letter}{start}")
            if end:
                found.append(f"{end_letter}{end}")
    return found


def status_problems(text, decision=D1_RECORD):
    """Every way the section 0 table fails to give each part a valid status."""
    sections = _sections(text)
    problems, declared = [], {}
    status_table = sections["0. Ratification status"]
    for cells in _table_rows(status_table):
        part, status = cells[0], cells[1] if len(cells) > 1 else ""
        ids = _ids(part)
        if ids:
            valid = all(
                status == (RATIFIED if rid == "D1" else PROPOSED) for rid in ids
            )
        else:
            valid = status == RATIFIED or status.startswith(RATIFIED + ": ")
        if not valid or len(cells) != 2:
            problems.append(f"invalid status {status!r} for {part!r}")
        for rid in ids:
            declared[rid] = declared.get(rid, 0) + 1

    limits = next(v for k, v in sections.items() if k.startswith("4.2 Limits"))
    spec_ids = set()
    for row in _table_rows(sections["3. Requirement rows"]) + _table_rows(limits):
        spec_ids.update(_ids(row[0]))
    if not {"R1", "D1", "S6"} <= spec_ids:
        problems.append("could not read the section 3 and 4.2 tables")
    problems += [f"no status line for {r}" for r in sorted(spec_ids - declared.keys())]
    problems += [
        f"repeated status line for {r}" for r in sorted(declared) if declared[r] > 1
    ]
    problems += [f"unknown row {r}" for r in sorted(declared.keys() - spec_ids)]

    record = decision.read_text() if decision.is_file() else ""
    if (
        f"(decision-records/{D1_RECORD.name})" not in status_table
        or not record.startswith("# DR-0002 — D1 ")
        or record.splitlines()[2:3] != ["Status: RATIFIED"]
        or f"(../../verification/records/{D1_EVIDENCE.name})" not in record
        or not D1_EVIDENCE.is_file()
    ):
        problems.append("D1 requires ratified DR-0002 and its verification record")
    return problems


class SpecStatus(unittest.TestCase):
    def setUp(self):
        self.text = SPEC.read_text()

    def _replace(self, old, new):
        self.assertEqual(self.text.count(old), 1, f"fixture text not unique: {old!r}")
        return self.text.replace(old, new)

    def test_status_header_is_partial_and_points_at_section_0(self):
        header = self.text.splitlines()[2]
        self.assertEqual(
            header, "Status: PARTIALLY RATIFIED \u2014 per part, in section 0"
        )

    def test_record_status_agrees_with_spec(self):
        self.assertTrue(
            RECORD.read_text().splitlines()[2].startswith("Status: PARTIALLY RATIFIED"),
            "DR-0001 must carry the same partial status as the spec it ratifies",
        )

    def test_every_part_has_one_valid_status(self):
        self.assertEqual(status_problems(self.text), [])

    def test_d1_requires_its_decision_and_evidence(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / D1_RECORD.name
            self.assertIn("D1 requires", " ".join(status_problems(self.text, path)))
            for old, new in (
                ("Status: RATIFIED", "Status: proposed"),
                (D1_EVIDENCE.name, "unknown.md"),
            ):
                with self.subTest(old=old):
                    path.write_text(D1_RECORD.read_text().replace(old, new))
                    self.assertIn(
                        "D1 requires", " ".join(status_problems(self.text, path))
                    )
        unlinked = self._replace(D1_RECORD.name, "missing.md")
        self.assertIn("D1 requires", " ".join(status_problems(unlinked)))

    def test_bad_row_status_is_rejected(self):
        for part, allowed in (
            ("§3 row D1", RATIFIED),
            ("R1, R2, E1, E2, E3, E4, E5, D2, D3, T1, P1, A1, V1, V2", PROPOSED),
            ("S1, S2, S3, S4, S5, S6", PROPOSED),
        ):
            good = f"{part} | {allowed} |"
            wrong = PROPOSED if allowed == RATIFIED else RATIFIED
            for status in (
                "",
                "**approved**",
                "proposed?",
                wrong,
                "**proposed**, R1 **RATIFIED**",
                f"{allowed} | {allowed}",
            ):
                with self.subTest(part=part, status=status):
                    problems = status_problems(
                        self._replace(good, f"{part} | {status} |")
                    )
                    self.assertEqual(len(problems), 1, problems)
                    self.assertIn("invalid status", problems[0])
            with self.subTest(part=part, status="no cell"):
                problems = status_problems(self._replace(good, f"{part} |"))
                self.assertIn("invalid status", " ".join(problems))

    def test_d1_cannot_share_its_status_with_another_row(self):
        text = self._replace("§3 row D1 |", "§3 rows D1, D2 |")
        text = text.replace("E5, D2, D3,", "E5, D3,")
        self.assertIn("invalid status", " ".join(status_problems(text)))

    def test_bad_part_status_is_rejected(self):
        for status in ("", "**approved**: "):
            with self.subTest(status=status):
                mutated = self._replace(
                    "| **RATIFIED**: the definitions", f"| {status}the definitions"
                )
                self.assertIn("invalid status", " ".join(status_problems(mutated)))

    def test_undeclared_and_repeated_rows_are_rejected(self):
        added = self._replace("| V2 | LVS |", "| X9 | New row | | | | |\n| V2 | LVS |")
        self.assertEqual(status_problems(added), ["no status line for X9"])
        repeated = self._replace(
            "S1, S2, S3, S4, S5, S6 |", "S1, S2, S3, S4, S5, S6, R1 |"
        )
        self.assertEqual(status_problems(repeated), ["repeated status line for R1"])
        repeated = self._replace("§3 row D1 |", "§3 row D1, D1 |")
        self.assertEqual(status_problems(repeated), ["repeated status line for D1"])
        missing = self._replace("| §3 row D1 | **RATIFIED** |\n", "")
        self.assertEqual(status_problems(missing), ["no status line for D1"])
        unknown = self._replace("S5, S6 |", "S5, S6, X9 |")
        self.assertEqual(status_problems(unknown), ["unknown row X9"])


if __name__ == "__main__":
    unittest.main()
