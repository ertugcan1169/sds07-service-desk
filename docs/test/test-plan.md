# Test Plan – SDS-07 IT Service Desk and Process Tracking System

| | |
|---|---|
| **Identifier** | SDS07-TP-01, version 1.3 (final) |
| **Standard** | IEEE 829-2008, Level Test Plan (system and integration level) |
| **Date** | 07.12.2026 |
| **Prepared by** | Emine Esra Çiçek (test plan and report owner, SRS 2.6) |
| **Project group** | SDS-07: Ertuğ Can Demirci, Ayşe Selin Şahin, Emine Esra Çiçek |
| **Related documents** | SRS v1.3 (requirements, Table 7.2, Table 9.1 traceability matrix); SDD Section 4.3 and `docs/sdd/traceability.md`; Test Report SDS07-TR-01 (`docs/test/test-report.md`); Progress Reports 1–5 |

## 1. Introduction

### 1.1 Purpose

This plan describes how the SDS-07 web application is tested: what is tested, how, with which tools and data, and when a test run passes. It covers the automated tests in the repository and the checks that CI runs on every pull request.

### 1.2 Scope

In scope: the Django application (modules `accounts`, `tickets`, `sla`, `quality`) as delivered in Sprints 1–5 (final release). Out of scope: deployment, the hosting environment and manual usability testing (see section 4).

### 1.3 Test levels

| Level | What it covers | How |
|---|---|---|
| Unit | Model rules: status transitions, rating rounding, audit log immutability, KPI formulas | `pytest` functions calling models and services directly |
| Integration | View + form + model + template together, role permissions (HTTP 403/404), audit entries | Django test client (`client.get/post`) |
| System (automated acceptance) | End-to-end flows across modules: ticket → survey → KPI; change request → audit trail; corrective action lifecycle | Django test client with data built in the test |
| Static checks | Code style and missing migrations | `flake8`, `manage.py makemigrations --check --dry-run` |

## 2. Test items

| Item | Module / files | Owner |
|---|---|---|
| Accounts, roles, login, user management | `accounts/` | Ertuğ, Selin |
| Tickets, comments, attachments, ticket lifecycle | `tickets/` | Selin, Ertuğ |
| Audit trail (AuditLog) | `tickets/models.py`, `tickets/admin.py` | Esra |
| Change management | `tickets/` (ChangeRequest) | Selin |
| SLA policies, deadlines, at-risk warning, breaches and escalation | `sla/` | Ertuğ, Esra |
| Corrective actions, KPI targets and dashboard, satisfaction survey, procedures, demo data | `quality/` | Esra, Selin |

Version under test: release **v1.0.0** on `main` (all feature branches merged on 06.12.2026) and the final pull request PR #8 (`esra-final`), which adds PR #6, PR #7, FR-19 and the per-category FR-44 rule on top of it.

## 3. Features to be tested

Requirement numbers follow the SRS. Test case IDs TC-09 to TC-24 are the IDs used in Progress Reports 3, 4 and 5; TC-25 to TC-34 were added for the SLA engine. They are written as `# TC-xx` comments above the test functions.

| Feature (SRS) | Requirements | Test file(s) | Test case IDs |
|---|---|---|---|
| Accounts and roles (3.1) | FR-01 – FR-05, NFR-02 | `accounts/tests.py` | – |
| Incident management (3.2) | FR-06 – FR-14 | `tickets/tests.py` | TC-09 – TC-14 |
| Change management (3.4) | Change types, approval, result, audit trail | `tickets/tests.py` | TC-15, TC-16 |
| SLA policies (3.3, 6.2) | Default policies, admin-only editing, no retroactive changes (RSK-13) | `sla/tests.py` | TC-17 – TC-19 |
| SLA at-risk, breaches and escalation (3.3) | FR-19 – FR-21, FR-44 breach rule | `sla/tests.py`, `sla/test_fr19_and_category_rule.py` | TC-25 – TC-34 |
| Audit trail (3.9, ISO 9001 7.5.3) | FR-14, "never edited" | `tickets/test_audit_log.py` | – |
| Customer satisfaction (3.5) | FR-27 – FR-29, FR-37, FR-39 | `quality/test_surveys.py` | – |
| KPI dashboard and reports (3.6, 7.2) | FR-30 – FR-32, FR-38, FR-46 – FR-48, NFR-14 | `quality/test_kpi_nfr14.py`, `quality/tests.py` | TC-24 |
| Corrective actions (3.7, ISO 9001 10.2) | FR-40 – FR-45, FR-48 | `quality/test_corrective_actions.py`, `quality/test_fr44_auto_corrective_action.py` | – |
| Documented procedures (3.8, 8) | FR-49 – FR-51, procedure content per SRS section 8 | `quality/tests.py`, `quality/test_procedures_srs.py` | TC-20 – TC-22 |
| Demo / test data | PLN-07 | `quality/test_seed_demo_data.py` | – |

The full requirement → design → test mapping for the quality module and audit trail is in `docs/sdd/traceability.md`.

## 4. Features not to be tested (in this plan)

| Feature | Reason |
|---|---|
| FR-22, FR-34, FR-36, FR-52, FR-53, FR-54 (Should) | Not implemented (post-release backlog) |
| Owner notification for overdue actions (FR-43, second half, Should) | Not implemented; overdue highlighting is tested |
| NFR-04, NFR-05 performance (1,000 tickets) | Needs a timed test with a large data set; not part of the automated suite |
| NFR-13 session timeout | Setting not configured yet |
| Usability, browser compatibility, deployment | Manual checks, outside the automated suite |

## 5. Approach

1. **Automated tests with pytest and pytest-django.** Each test creates its own data in an empty test database. Tests do not depend on each other, so they can run in any order.
2. **Role boundary testing (NFR-02, OWASP A01).** Every new page has a test proving that roles without access get HTTP 403, or 404 where records are hidden (rule from Progress Report 2, RSK-09).
3. **Boundary value analysis.** Examples: 10 MB attachment limit (TC-10), 7-day reopen window (TC-14), rating rounding at .33/.67, corrective action due date versus done date.
4. **State transition testing.** Ticket, change request and corrective action status flows are tested with allowed and disallowed transitions.
5. **Hand-calculated oracle (NFR-14).** A fixed set of 5 tickets is defined in `quality/test_kpi_nfr14.py`. The expected KPI values are calculated by hand from the Table 7.2 formulas, written in the file, and compared with the system to one decimal place.
6. **Continuous integration.** GitHub Actions (`.github/workflows/ci.yml`) runs `flake8`, the migration check and `pytest` on every pull request and on pushes to `main`.
7. **Demo data.** `python manage.py seed_demo_data` creates a repeatable data set (6 users in all 4 roles, 5 categories, 8 tickets, 3 surveys) for manual checks and demos.

## 6. Pass / fail criteria

| Level | Pass when |
|---|---|
| Single test case | The `pytest` function finishes without a failed assertion or error |
| Test run | All tests pass, `flake8` reports nothing, and `makemigrations --check` finds no missing migration |
| Pull request | The CI run on GitHub is green |
| Release (end of project) | The test run passes on `main`, every Must requirement in scope has at least one passing test, and no open defect has High impact |

## 7. Suspension and resumption criteria

- **Suspend** the run when the test database cannot be created, the dependencies in `requirements.txt` cannot be installed, or more than half of the tests fail for the same cause (for example a broken migration).
- **Resume** after the cause is fixed. The whole suite is run again, not only the failed tests.

## 8. Test deliverables

| Deliverable | Location |
|---|---|
| Test plan (this document) | `docs/test/test-plan.md` |
| Test cases (automated) | `*/tests.py`, `*/test_*.py` |
| Traceability matrix | `docs/sdd/traceability.md`, SRS Table 9.1 |
| Test logs | GitHub Actions run logs per pull request |
| Test report | `docs/test/test-report.md` |

## 9. Environment

| Item | Local | CI |
|---|---|---|
| OS | Windows 11 | Ubuntu (GitHub-hosted runner, `ubuntu-latest`) |
| Python | 3.13 | 3.12 |
| Django | 5.2 | 5.2 |
| Test tools | pytest, pytest-django, flake8 | same |
| Database | SQLite (temporary test database) | same |

Settings: `config.settings` (from `pytest.ini`). No external services or network access are needed.

## 10. Responsibilities

| Person | Responsibility |
|---|---|
| Emine Esra Çiçek | Test plan and report; tests for the quality module, audit trail, surveys, KPIs, NFR-14, FR-19 and FR-44 |
| Ayşe Selin Şahin | Tests for accounts UI, tickets, change management and procedures |
| Ertuğ Can Demirci | CI pipeline; tests for SLA policies, breaches and roles; final V&V sign-off (PLN-13) |
| Every author | Every pull request includes tests for new behaviour and a 403 test for new pages |

## 11. Schedule

| Sprint | Testing activity |
|---|---|
| 1–2 | Model and role tests (accounts, KPITarget, CorrectiveAction) |
| 3 | Ticket, attachment, reopen and audit trail tests (TC-09 – TC-14) |
| 4 | Change management and SLA tests (TC-15 – TC-19); corrective action workflow |
| 5 (final) | Procedure and KPI export tests (TC-20 – TC-24); procedure content review; surveys, KPI dashboard and NFR-14; full regression on `main` / v1.0.0 (done 07.12.2026); SLA at-risk, breach, escalation and FR-44 tests (TC-25 – TC-34); final test report. Not done: performance test (NFR-04/05) |

## 12. Risks and contingencies

| Risk | Impact | Contingency |
|---|---|---|
| Feature branches are not merged into `main`, so the final version is never tested as a whole | High | Closed: merged on 06.12.2026 (PRs #2 – #5), tagged v1.0.0, full suite passed on `main` |
| Tests that depend on the current date (7-day reopen, monthly trend) fail around month or day boundaries | Medium | Tests build their dates relative to "now" and check the month that contains the data |
| Missing features (SLA breach, FR-44) leave requirements untested | Medium | Closed: FR-19 – FR-21 and FR-44 implemented and tested in PR #8 |
| CI Python version (3.12) differs from local (3.13) | Low | CI is the reference; both are run before merging |

## 13. Approvals

| Name | Role | Date | Signature |
|---|---|---|---|
| Emine Esra Çiçek | Test plan owner | | |
| Ertuğ Can Demirci | Project lead / V&V sign-off | | |
| Ayşe Selin Şahin | Developer | | |
