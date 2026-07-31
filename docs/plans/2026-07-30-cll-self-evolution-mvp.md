# CLL Knowledge Base Self-Evolution MVP Implementation Plan

> **For agent:** REQUIRED SUB-SKILL: Use test-driven implementation and verification before completion.

**Goal:** Build a zero-dependency local maintenance system that gives the Markdown knowledge base stable page identities, source/claim traceability, freshness awareness, impact analysis, and auditable candidate change events without automatically rewriting medical content.

**Architecture:** Markdown remains the human-facing content layer. JSON registries describe sources and medical claims. A Python standard-library maintenance core parses front matter, generates a content manifest, validates metadata and links, computes freshness, maps source changes to affected claims/pages, and records candidate change events. Generated state and reports remain separate from authored clinical pages.

**Tech Stack:** Python 3.12 standard library, JSON, Markdown/YAML-style front matter, `unittest`.

## Scope

Included:

- Stable `page_id` assignment for all Markdown pages.
- Source and medical-claim registries.
- Page manifest with SHA-256 fingerprints.
- Metadata and local-link validation.
- Freshness report.
- Source → claim → page impact analysis.
- Manual change-event creation with an explicit “candidate only” state.
- Tests and a one-command local maintenance run.

Deferred:

- Scheduled network monitoring.
- Automatic retrieval from paywalled or authenticated sources.
- AI-generated medical text patches.
- Formal multi-role publication gates.
- Automatic publication.

## Task 1: Test the maintenance core

**Status:** complete

**Files:**

- Create: `CLL-Knowledge-Base/90_维护管理/automation/tests/test_kb_core.py`

**Steps:**

1. Write tests for front-matter parsing.
2. Write tests for stable page-ID assignment and idempotency.
3. Write tests for manifest fingerprints.
4. Write tests for missing metadata and broken-link detection.
5. Write tests for freshness calculation.
6. Write tests for source-to-page impact analysis.
7. Run `python3 -m unittest discover -s CLL-Knowledge-Base/90_维护管理/automation/tests -v`.
8. Verify tests fail because `kb_core` does not exist.

## Task 2: Implement the minimal core

**Status:** complete

**Files:**

- Create: `CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_core.py`
- Create: `CLL-Knowledge-Base/90_维护管理/automation/scripts/kb_maintain.py`

**Steps:**

1. Implement only the functions required by the failing tests.
2. Provide CLI commands: `assign-ids`, `validate`, `manifest`, `freshness`, `impact`, `event`, and `run`.
3. Re-run the full tests and verify they pass.
4. Refactor only after the tests are green.

## Task 3: Add machine registries and schema

**Status:** complete

**Files:**

- Create: `CLL-Knowledge-Base/90_维护管理/automation/registry/sources.json`
- Create: `CLL-Knowledge-Base/90_维护管理/automation/registry/claims.json`
- Create: `CLL-Knowledge-Base/90_维护管理/automation/registry/trials.json`
- Create: `CLL-Knowledge-Base/90_维护管理/automation/schemas/page.schema.json`

**Steps:**

1. Register the currently verified iwCLL, NCI, BSH, Chinese guideline, and LRF sources.
2. Register the initial definition, diagnosis, observation, treatment-start, and baseline-assessment claims.
3. Add a small key-trial discovery registry without encoding trial conclusions.
4. Define the intended page metadata contract.
5. Validate all JSON with `python3 -m json.tool`.

## Task 4: Migrate current pages

**Status:** complete

**Files:**

- Modify: all Markdown files under `CLL-Knowledge-Base/`.
- Modify: four existing clinical content pages.

**Steps:**

1. Run `assign-ids` to add stable IDs without changing existing IDs.
2. Add `source_ids`, `claim_ids`, `risk_class`, and review timing to the four existing clinical pages.
3. Run metadata and link validation.
4. Generate the manifest and freshness report.

## Task 5: Prove impact analysis and event logging

**Status:** complete

**Files generated:**

- `automation/state/content-manifest.json`
- `automation/state/dependency-graph.json`
- `automation/reports/quality-report.md`
- `automation/reports/freshness.md`
- `automation/queue/detected/*.json`

**Steps:**

1. Run impact analysis for `iwcll_2018`.
2. Create a synthetic low-risk test event clearly marked as nonclinical and candidate-only.
3. Verify the event lists affected claims and pages.
4. Remove or archive the synthetic event after verification if it could be confused with a real update.

## Task 6: Document operation and verify

**Status:** complete

**Files:**

- Create: `CLL-Knowledge-Base/90_维护管理/automation/README.md`
- Modify: `CLL-Knowledge-Base/90_维护管理/自更新进化方案.md`

**Steps:**

1. Document commands, outputs, boundaries, and failure handling.
2. Run the test suite.
3. Run the full maintenance command.
4. Run `git diff --check`.
5. Confirm no broken local links and no automatic medical-content publication.
