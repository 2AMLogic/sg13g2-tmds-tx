"""Check that every spec row carries an explicit ratification status.

`spec/target-spec.md` is partially ratified (its section 0): the definitions,
corner grid, scenario set, power boundary and evidence tier are ratified, and
every numbered requirement row is proposed until section 6 evidence is recorded
for it.  The failure this guards against is a row added to section 3 or 4.2
later and left out of the section 0 table, which would leave its status to be
inferred from the file-level header -- the exact conflation the EE key's review
of head 5ef4663 rejected.  Run standalone: python3 -I test_spec_status.py
"""

import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SPEC = REPO / "spec" / "target-spec.md"
RECORD = REPO / "spec" / "decision-records" / "DR-0001-target-spec.md"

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
        cells = [c.strip() for c in line.strip("|").split("|")]
        if set("".join(cells)) <= set("-: "):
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


class SpecStatus(unittest.TestCase):
    def setUp(self):
        self.text = SPEC.read_text()
        self.sections = _sections(self.text)

    def test_status_header_is_partial_and_points_at_section_0(self):
        header = self.text.splitlines()[2]
        self.assertEqual(header, "Status: PARTIALLY RATIFIED \u2014 per part, in section 0")
        self.assertIn("0. Ratification status", self.text)

    def test_record_status_agrees_with_spec(self):
        self.assertTrue(
            RECORD.read_text().splitlines()[2].startswith("Status: PARTIALLY RATIFIED"),
            "DR-0001 must carry the same partial status as the spec it ratifies",
        )

    def test_every_row_id_has_exactly_one_status_line(self):
        status_rows = _table_rows(self.sections["0. Ratification status"])
        self.assertTrue(status_rows, "section 0 has no status table")

        declared = {}  # id -> list of statuses claiming it
        for part, status in ((r[0], r[1]) for r in status_rows):
            for rid in _ids(part):
                declared.setdefault(rid, []).append(status)

        rows = _table_rows(self.sections["3. Requirement rows"])
        self.assertTrue(rows, "section 3 has no requirement table")
        limits = _table_rows(next(v for k, v in self.sections.items() if k.startswith("4.2 Limits")))
        self.assertTrue(limits, "section 4.2 has no limit table")

        spec_ids = set()
        for row in rows + limits:
            spec_ids |= _ids(row[0])
        self.assertIn("R1", spec_ids)
        self.assertIn("S6", spec_ids)

        missing = sorted(r for r in spec_ids if r not in declared)
        self.assertEqual(
            missing, [], f"rows with no section 0 status line: {missing}"
        )
        doubled = sorted(r for r in spec_ids if len(declared[r]) > 1)
        self.assertEqual(
            doubled, [], f"rows claimed by more than one section 0 line: {doubled}"
        )

    def test_numbered_rows_are_proposed(self):
        """No section 3 or 4.2 row may be marked ratified without its evidence."""
        for part, status in ((r[0], r[1]) for r in _table_rows(self.sections["0. Ratification status"])):
            if _ids(part) and "RATIFIED" in status.upper():
                self.fail(
                    f"{part!r} marks numbered rows RATIFIED; a row is ratified only by "
                    "a later decision record carrying its section 6 evidence"
                )


if __name__ == "__main__":
    unittest.main()
