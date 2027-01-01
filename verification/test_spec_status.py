"""Check that every spec row carries an explicit ratification status.

`spec/target-spec.md` is partially ratified (its section 0): the definitions,
corner grid, scenario set, power boundary and evidence tier are ratified, and
every numbered requirement row is proposed until section 6 evidence is recorded
for it.  A row left out of the section 0 table, or listed there with an empty or
unknown status, would leave its status to be inferred from the file-level
header -- the conflation the EE key's review of head 5ef4663 rejected.  A
decision record that ratifies a row updates the allowed status here as well.
Run standalone: python3 -I test_spec_status.py
"""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "spec" / "target-spec.md"
RECORD = REPO / "spec" / "decision-records" / "DR-0001-target-spec.md"

ROW_STATUS = "**proposed**"  # the only status a numbered row may carry today
PART_STATUS = "**RATIFIED**"  # un-numbered parts: this, then an optional ": scope"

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
    found = set()
    for letter, start, end_letter, end in ID_RE.findall(cell):
        if end and (end_letter or letter) == letter:
            for n in range(int(start), int(end) + 1):
                found.add(f"{letter}{n}")
        else:
            found.add(f"{letter}{start}")
            if end:
                found.add(f"{end_letter}{end}")
    return found


def status_problems(text):
    """Every way the section 0 table fails to give each part a valid status."""
    sections = _sections(text)
    problems, declared = [], {}
    for cells in _table_rows(sections["0. Ratification status"]):
        part, status = cells[0], cells[1] if len(cells) > 1 else ""
        ids = _ids(part)
        if ids:
            valid = status == ROW_STATUS
        else:
            valid = status == PART_STATUS or status.startswith(PART_STATUS + ": ")
        if not valid:
            problems.append(f"invalid status {status!r} for {part!r}")
        for rid in ids:
            declared[rid] = declared.get(rid, 0) + 1

    limits = next(v for k, v in sections.items() if k.startswith("4.2 Limits"))
    spec_ids = set()
    for row in _table_rows(sections["3. Requirement rows"]) + _table_rows(limits):
        spec_ids |= _ids(row[0])
    if not {"R1", "S6"} <= spec_ids:
        problems.append("could not read the section 3 and 4.2 tables")
    problems += [f"no status line for {r}" for r in sorted(spec_ids - declared.keys())]
    problems += [f"repeated status line for {r}" for r in sorted(declared) if declared[r] > 1]
    return problems


class SpecStatus(unittest.TestCase):
    def setUp(self):
        self.text = SPEC.read_text()

    def _replace(self, old, new):
        self.assertEqual(self.text.count(old), 1, f"fixture text not unique: {old!r}")
        return self.text.replace(old, new)

    def test_status_header_is_partial_and_points_at_section_0(self):
        header = self.text.splitlines()[2]
        self.assertEqual(header, "Status: PARTIALLY RATIFIED \u2014 per part, in section 0")

    def test_record_status_agrees_with_spec(self):
        self.assertTrue(
            RECORD.read_text().splitlines()[2].startswith("Status: PARTIALLY RATIFIED"),
            "DR-0001 must carry the same partial status as the spec it ratifies",
        )

    def test_every_part_has_one_valid_status(self):
        self.assertEqual(status_problems(self.text), [])

    def test_bad_row_status_is_rejected(self):
        for part in ("R1, R2, E1, E2, E3, E4, E5, D1, D2, D3, T1, P1, A1, V1, V2",
                     "S1, S2, S3, S4, S5, S6"):
            good = f"{part} | {ROW_STATUS} |"
            for status in ("", "**approved**", "proposed?", "**RATIFIED**",
                           "**proposed**, R1 **RATIFIED**"):
                with self.subTest(part=part, status=status):
                    problems = status_problems(self._replace(good, f"{part} | {status} |"))
                    self.assertEqual(len(problems), 1, problems)
                    self.assertIn("invalid status", problems[0])
            with self.subTest(part=part, status="no cell"):
                problems = status_problems(self._replace(good, f"{part} |"))
                self.assertIn("invalid status", " ".join(problems))

    def test_bad_part_status_is_rejected(self):
        for status in ("", "**approved**: "):
            with self.subTest(status=status):
                mutated = self._replace("| **RATIFIED**: the definitions", f"| {status}the definitions")
                self.assertIn("invalid status", " ".join(status_problems(mutated)))

    def test_undeclared_and_repeated_rows_are_rejected(self):
        added = self._replace("| V2 | LVS |", "| X9 | New row | | | | |\n| V2 | LVS |")
        self.assertEqual(status_problems(added), ["no status line for X9"])
        repeated = self._replace("S1, S2, S3, S4, S5, S6 |", "S1, S2, S3, S4, S5, S6, R1 |")
        self.assertEqual(status_problems(repeated), ["repeated status line for R1"])


if __name__ == "__main__":
    unittest.main()
