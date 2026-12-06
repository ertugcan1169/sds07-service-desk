# Test Report – SDS-07 IT Service Desk and Process Tracking System

| | |
|---|---|
| **Identifier** | SDS07-TR-01, version 1.1 (final release, Report 5) |
| **Standard** | IEEE 829-2008, Level Test Report |
| **Date** | 03.12.2026 |
| **Prepared by** | Emine Esra Çiçek |
| **Test plan** | SDS07-TP-01 (`docs/test/test-plan.md`) |
| **Version tested** | Branch `esra-sprint4` (PR #4), latest commit. Contains `selin-tickets` (Sprints 1–5) plus PRs #3 and #4. |

## 1. Summary

All **72 automated tests passed** (0 failed, 0 skipped). The style check (`flake8`) and the missing-migration check also passed. The suite also runs on GitHub Actions for every pull request; all runs on PR #3 and PR #4 (CI #1 – #5) passed.

Features in scope for Sprints 1–5 are covered by at least one passing test. The features not yet implemented (SLA breach detection and escalation, automatic corrective actions FR-44, overdue notifications, session timeout) and the performance requirements (NFR-04, NFR-05) were not tested. They are listed in section 5.

## 2. Test runs

| Run | Environment | Command | Result | Duration |
|---|---|---|---|---|
| Local | Windows 11, Python 3.13, Django 5.2, SQLite | `pytest -q` | 72 passed | 85 s |
| Local | same | `flake8` | No findings | – |
| Local | same | `python manage.py makemigrations --check --dry-run` | No changes detected | – |
| CI #1 | GitHub Actions, Ubuntu, Python 3.12 | flake8 + migration check + pytest (PR #3) | Passed | 38 s |
| CI #2 | same | same (PR #4, opened) | Passed | 51 s |
| CI #3 | same | same (PR #4, SDD and TC labels) | Passed | 45 s |
| CI #5 | same | same (PR #4, procedure revision and final documents) | Passed | 45 s |

## 3. Results by module

| Test file | Feature | Tests | Passed | Failed |
|---|---|---|---|---|
| `accounts/tests.py` | Login, roles, user management (FR-01 – FR-05, NFR-02) | 8 | 8 | 0 |
| `tickets/tests.py` | Incidents, attachments, reopen, change requests (TC-09 – TC-16) | 8 | 8 | 0 |
| `tickets/test_audit_log.py` | Audit trail, immutability, action type (FR-14) | 5 | 5 | 0 |
| `sla/tests.py` | SLA policies (TC-17 – TC-19) | 3 | 3 | 0 |
| `quality/tests.py` | Procedures, KPI report and CSV/PDF export (TC-20 – TC-24) | 5 | 5 | 0 |
| `quality/test_procedures_srs.py` | Procedure content per SRS section 8, version history kept | 10 | 10 | 0 |
| `quality/test_corrective_actions.py` | Corrective action workflow (FR-40 – FR-45, FR-48) | 13 | 13 | 0 |
| `quality/test_surveys.py` | Satisfaction survey and analysis (FR-27 – FR-29, FR-37, FR-39) | 14 | 14 | 0 |
| `quality/test_kpi_nfr14.py` | KPI correctness, colours, monthly trend (FR-30, FR-38, FR-46, FR-47, NFR-14) | 4 | 4 | 0 |
| `quality/test_seed_demo_data.py` | Demo data (PLN-07) | 2 | 2 | 0 |
| **Total** | | **72** | **72** | **0** |

Parametrised tests count once per parameter set. For example, the rating-rounding test runs 5 cases and the "manager only" test runs once per role.

### 3.1 Test cases named in the progress reports

| TC ID | Test | Result |
|---|---|---|
| TC-09 | `test_create_ticket_with_attachment_and_audit_log` | Passed |
| TC-10 | `test_attachment_size_limit_10mb` | Passed |
| TC-11 | `test_end_user_sees_only_own_tickets_and_cannot_view_others` | Passed |
| TC-12 | `test_internal_notes_hidden_from_end_user` | Passed |
| TC-13 | `test_status_transitions_and_audit_trail` | Passed |
| TC-14 | `test_reopen_within_7_days_and_blocked_after_7_days` | Passed |
| TC-15 | `test_end_user_cannot_access_change_requests` | Passed |
| TC-16 | `test_change_request_full_lifecycle_and_audit_trail` | Passed |
| TC-17 | `test_default_sla_policies_seeded` | Passed |
| TC-18 | `test_non_admin_blocked_from_sla_policies` | Passed |
| TC-19 | `test_admin_updates_sla_policy_applies_only_to_new_tickets` | Passed |
| TC-20 | `test_seed_procedures_and_kpi_targets_present` | Passed |
| TC-21 | `test_staff_can_read_procedures_but_end_user_forbidden` | Passed |
| TC-22 | `test_admin_can_publish_new_procedure_version_and_history_is_kept` | Passed |
| TC-23 | `test_procedure_links_appear_on_ticket_change_and_corrective_action_pages` | Passed |
| TC-24 | `test_manager_kpi_report_and_csv_pdf_exports` | Passed |

### 3.2 NFR-14 – KPI correctness against hand calculation

Data set: 5 fixed tickets defined in `quality/test_kpi_nfr14.py` (2 Closed, 1 Resolved, 1 In Progress, 1 Open; 2 surveys).

| KPI (Table 7.2) | Hand calculation | System value | Match |
|---|---|---|---|
| SLA compliance rate | 2 / 3 × 100 = 66.7 % | 66.7 % | Yes |
| Average resolution time | (10 + 30 + 5) / 3 = 15.0 h | 15.0 h | Yes |
| First response time | (1 + 2 + 0.5 + 3) / 4 = 1.6 h | 1.6 h | Yes |
| Customer satisfaction score | (5 + 3) / 2 = 4.0 | 4.0 | Yes |
| Survey response rate | 2 / 2 × 100 = 100.0 % | 100.0 % | Yes |
| Open tickets (not Closed) | 3 | 3 | Yes |

FR-47 colours for the same data were also checked: SLA compliance red (below 81 %, the amber limit), all others green.

### 3.3 Manual check with demo data

After `migrate` and `seed_demo_data`, the KPI report, CSV export, satisfaction results and corrective action pages were opened as the demo manager (`manager1`). All returned HTTP 200, and all seven Table 7.2 KPIs showed values or "N/A" where no data existed (change success rate and closure rate, because the demo set has no implemented changes or due corrective actions).

## 4. Defects found and fixed during Sprints 3–5

These problems were found through testing and code review. Each one is fixed and covered by a test or a CI check.

| # | Defect | Found by | Impact | Fix (commit) |
|---|---|---|---|---|
| D-01 | Audit log entries could be edited or deleted (code, bulk update, admin) | Review against SRS 3.9 "never edited" | High | Append-only model and read-only admin (`c625cf4`) |
| D-02 | CI workflow sat in `accounts/.github/workflows/`, so GitHub never ran it | No checks shown on PR #3 | High | Moved to `.github/workflows/` (`2184ff3`) |
| D-03 | `.gitignore` had `.vscode/media/` on one line, so neither folder was ignored and test uploads could be committed (RSK-12) | Untracked `media/` after a test run | Medium | Split into two lines (`5eb3e08`) |
| D-04 | Corrective action closure rate counted actions finished after their due date | NFR-14-style check against Table 7.2 | Medium | `done_at` field and "done by due date" rule (`f20f504`) |
| D-05 | "Open corrective actions" on the dashboard also counted Done actions | Review against FR-30 | Low | Count only Open and In Progress (`34b8031`) |
| D-06 | Customer satisfaction score and survey response rate were not calculated, so 2 of 7 Table 7.2 KPIs were missing | KPI page review | High | Survey model and KPI rows (`34b8031`) |
| D-07 | Audit entries had no action type, which Report 3 (WP-17) describes | Report vs. code check | Low | `action` field with backfill migration (`8fb01c7`) |
| D-08 | Seeded procedures PR-01, PR-03, PR-05 and PR-06 missed steps required by SRS section 8 (survey step, Standard change pre-approval, one-month KPI check, storing review minutes) | Procedure content review (Report 5) | Medium | Version 2 published by migration `quality/0004`; version 1 kept as archive |

No open defects in the tested scope.

## 5. Variances and items not tested

| Item | Status | Next step |
|---|---|---|
| SLA breach detection and escalation (SRS 3.3, SLABreach) | Not implemented | Ertuğ; tests to be added with the feature |
| FR-44 automatic corrective actions | Not implemented (needs SLA breaches) | After SLABreach |
| FR-43 owner notification for overdue actions | Highlighting done and tested; notification not implemented | Should requirement; final sprint |
| NFR-04 / NFR-05 performance with 1,000 tickets | Not tested | Timed test in the final sprint |
| NFR-13 session timeout after 30 minutes | Not configured, not tested | Final sprint |
| Testing on `main` | Not possible yet: `main` has not received the feature branches | Merge PR #3 → PR #4 → `selin-tickets` → `main`, then run the suite on `main` |

## 6. Assessment

For the features implemented in Sprints 1–5, the system meets the pass criteria in test plan section 6: all tests pass, static checks pass, and CI is green on the open pull requests.

The release criterion is not met yet, because the branches are not merged into `main` and some Must requirements (SLA breach and escalation) are not implemented. The KPI formulas are confirmed correct against the hand calculation (NFR-14), which supports their use for the ISO 9001 clause 9.1 monthly review (PR-06).

## 7. Approvals

| Name | Role | Date | Signature |
|---|---|---|---|
| Emine Esra Çiçek | Test report owner | | |
| Ertuğ Can Demirci | Project lead / V&V sign-off | | |
| Ayşe Selin Şahin | Developer | | |
