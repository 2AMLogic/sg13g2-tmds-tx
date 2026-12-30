# sg13g2-tmds-tx — agent instructions

Open-source canary block: a DVI-mode TMDS transmitter on the IHP SG13G2 PDK,
designed and verified by AI agents — a **mixed-signal** block.

- **PDK**: IHP SG13G2 (open PDK).
  Digital: cocotb + Icarus, Yosys, OpenROAD. Analog: xschem + ngspice.
  Layout, DRC, and LVS go through klayout-tools (`klt`).
- **Friction protocol (the canary's job)**: every time klayout-tools is
  awkward, missing a capability, or wrong for what you need, file an issue at
  `2AMLogic/klayout-tools` describing the tool gap generically — that tracker is
  scoped to the tool, so keep design-specific detail (spec values, this repo's
  content) out of it and describe the gap, not the design.
- **Verification is the product**: no claim without a testbench. Recorded
  results are append-only evidence; a result is not superseded by deletion, it
  is superseded by a later record that says why.
- Spec changes go through `spec/` with a decision record. Agents do not relax
  the ratified spec to make a result pass.
- **Ratification is a merged PR, and the status line merges with it.**
  Open the record's PR with `Status: proposed`. When ready, set
  `Status: RATIFIED` or mark only the ratified rows for a partial ratification.
  Push the status change in the ratifying PR before requesting any review.
  A change to a spec row or bound needs an EE review and a market review; a
  process record (no spec row or bound) needs only the EE review, and a record
  whose classification is unclear gets both. The reviewers must be distinct,
  and neither may have authored the PR or the design. They follow
  centrally pinned instructions and record their reviews against that head.

  After the applicable reviews approve the current head, follow the normal
  Loom merge workflow. If Champion has placed a ratification hold, run
  `loom-daemon ratification-lane status <PR>` and wait for `GATE: PASS` on
  that head. The hold requires a market key even for an EE-only process
  record; that is a condition of the hold's gate, not an added review
  obligation for process records. If every added or changed row is out of
  market scope, the market reviewer's `not-applicable` verdict can clear that
  key alongside EE approval at the same head. The market review must include
  an `Out-of-scope rows` table explaining why each row is out of scope.
  [Ratification lane guide](.loom/docs/ratification-lane.md#a-market-not-applicable-17857)

  If you push again, repeat the reviews that apply on the new head. The
  operator's role in ratification is a 24-hour post-merge veto.
  The `2am/ratification` status has been retired. Keep reviewer files out of
  this repo. [Operator ruling](https://github.com/2AMLogic/loom/issues/16708)

- **Protect open-drain `sg13_hv_nmos` gates and drains when `VDD1V2` is down and external `AVCC = 3.465 V` is present.** Reuse the verified 8b/10b encoder RTL from `gf180-tmds-tx` / `sky130-tmds-tx` by pinned commit rather than rewriting it, and verify both pre-driver gate stress (`|VGS| ≤ 1.65 V` on LV, `≤ 3.3 V` on HV) and differential `TX+/TX-` routing symmetry after parasitic extraction.

## Harness bootstrap

Bootstrap `sim/harness/` and `verification/` from two siblings (issue #2):

- `2AMLogic/sg13g2-serdes` and `2AMLogic/sg13g2-pll` for IHP SG13G2 `.osdi` high-speed transient decks, `sg13g2_stdcell` synthesis/PnR setup, and `klt` DRC/LVS scripts.
- `2AMLogic/sky130-tmds-tx` and `2AMLogic/gf180-tmds-tx` for the DVI 1.0 8b/10b encoder RTL, cocotb disparity/blanking testbench, and differential eye/skew SPICE checker.

<!-- BEGIN LOOM ORCHESTRATION -->
This repository uses [Loom](https://github.com/2AMLogic/loom) for AI-powered development orchestration — see the Loom repository for the full guide (roles, labels, worktrees, configuration). When installed, Loom also writes a locally-substituted copy of that guide to `.loom/CLAUDE.md`.

Work is coordinated through `loom:` labels on issues and pull requests, and the same roles run either under `loom-daemon` or by hand in an attended session — daemon mode is optional. Create the labels once with `.loom/scripts/sync-labels.sh` (an install ships `.github/labels.yml` but does not create the labels on the forge). A pull request ready for review carries `loom:review-requested`; Judge reviews it and applies `loom:pr` (approved) or `loom:changes-requested`; Doctor fixes a `loom:changes-requested` pull request and returns it to `loom:review-requested`. Only a `loom:pr` pull request gets merged, and always via this repo's merge script (`.loom/scripts/merge-pr.sh`) — never a raw forge merge command such as `gh pr merge`. Full state machine: `.loom/docs/label-state-machine.md`.
<!-- END LOOM ORCHESTRATION -->

<!-- BEGIN REPO-SKILLS -->
This repository has [Repo Skills](https://github.com/2AMLogic/repo) v0.31.18 installed —
general repository hygiene and environment commands invoked as `/repo:<command>`. Run
`/repo:help` for the command list, or see `.claude/skills/repo/SKILL.md` for the full
guide. Hygiene commands apply safe, reversible fixes by default and report each
change; run with `--ask` to review first, and `--prune` to allow irreversible
removals. Managed by `install.sh` — edit outside the markers only.
<!-- END REPO-SKILLS -->
