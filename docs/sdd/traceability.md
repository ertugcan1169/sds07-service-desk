# SDD Traceability Matrix – Quality Module and Audit Trail

**Project:** SDS-07 IT Service Desk and Process Tracking System
**Standards:** IEEE 1016-2009 (design traceability), IEEE 829-2008 (test cases)
**Owner:** Emine Esra Çiçek
**Scope:** requirements owned by Esra (SRS 3.5, 3.6, 3.7, 7.2, 8, AuditLog in 3.9, NFR-14), the ISO 9001:2015 clause mapping of SRS Table 7.1, and the test case IDs TC-09 to TC-24 named in Progress Reports 3, 4 and 5.

Each row traces a requirement to the design elements that implement it and to the automated tests that verify it. Paths are relative to the repository root. Test names point to `pytest` functions.

## 1. Corrective actions (SRS 3.7, ISO 9001:2015 clause 10.2)

| Requirement | Design element (model / view / template) | Verified by |
|---|---|---|
| FR-40 Create a corrective action from a breach, low rating, failed change or on its own | `quality.models.CorrectiveAction.Source`; `quality.views.corrective_action_create`; `CorrectiveActionCreateForm`; `corrective_action_form.html`; low-rating link in `satisfaction_results.html` | `test_manager_creates_corrective_action`, `test_only_manager_can_open_create_page`, `test_results_show_low_ratings_and_averages` |
| FR-41 Record source, problem, root cause, planned action, owner, due date | `CorrectiveAction` fields; `corrective_action_update`; `CorrectiveActionAnalysisForm` | `test_full_lifecycle_open_to_verified` |
| FR-42 Open → In Progress → Done → Verified; only the manager verifies; manager can reopen with a note | `CorrectiveAction.ALLOWED_TRANSITIONS`, `check_transition`, `apply_transition`; `corrective_action_status` | `test_full_lifecycle_open_to_verified`, `test_status_cannot_skip_steps`, `test_manager_reopens_done_action_only_with_note`, `test_other_technician_cannot_change_action` |
| FR-43 Highlight overdue actions | `CorrectiveAction.is_overdue`; overdue filter and red rows in `corrective_action_list.html` | `test_overdue_actions_are_highlighted_and_filterable` |
| FR-44 Automatic corrective action for a failed or rolled-back change, and for a category with 3 or more SLA breaches in a month | `quality.services.open_corrective_action_for_failed_change` (called from `tickets.views.change_implement`); `sla.services.open_corrective_action_if_needed` (per category) | `quality/test_fr44_auto_corrective_action.py` (6 tests); TC-29, TC-34 |
| FR-45 List with filters by status, source, owner and due date | `corrective_action_list`; `CorrectiveActionFilterForm` | `test_list_filters_by_status_source_and_owner` |
| FR-48 Closure rate: actions closed on time ÷ actions due | `CorrectiveAction.done_at`; `quality.services.compute_kpi_report` (CA_CLOSURE_RATE) | `test_closure_rate_counts_only_actions_done_by_due_date` |
| NFR-02 Role boundaries (HTTP 403) | `accounts.decorators.role_required`; `_visible_actions` (technician sees own actions) | `test_end_user_cannot_see_corrective_actions`, `test_technician_sees_only_own_actions` |

## 2. Customer satisfaction (SRS 3.5, ISO 9001:2015 clause 9.1.2)

| Requirement | Design element | Verified by |
|---|---|---|
| FR-27 Survey with 3 questions rated 1–5 and comment; overall = rounded average | `quality.models.Survey`, `Survey.overall_rating`; `survey_answer`; `SurveyForm`; `survey_form.html`; "Rate this ticket" button in `ticket_detail.html` | `test_overall_is_rounded_average_of_three_ratings`, `test_end_user_answers_survey_for_closed_ticket`, `test_ticket_page_offers_survey_only_until_answered`, `test_only_ticket_creator_can_answer`, `test_survey_not_available_before_ticket_is_closed` |
| FR-28 Answer each ticket's survey only once | `Survey.ticket` one-to-one field | `test_survey_can_be_answered_only_once` |
| FR-29 List overall ratings 1–2 for manager review | `Survey.is_low_rating`; `satisfaction_results` (low ratings table) | `test_results_show_low_ratings_and_averages` |
| FR-37 Average per technician, category and question | `quality.services.satisfaction_breakdown` | `test_results_show_low_ratings_and_averages` |
| FR-39 Filter comments by rating, technician, category, date | `SurveyFilterForm`; `satisfaction_results` | `test_results_filter_by_rating_and_category`, `test_results_page_is_for_manager_only` |

## 3. KPI dashboard (SRS 3.6, Table 7.2, ISO 9001:2015 clause 9.1)

| Requirement | Design element | Verified by |
|---|---|---|
| Table 7.2 KPI targets | `quality.models.KPITarget`; `load_kpi_targets` command | `test_seed_procedures_and_kpi_targets_present` |
| FR-30 Dashboard with all KPIs and open corrective actions | `compute_kpi_report`; `kpi_report_view`; `kpi_report.html` | `test_kpi_page_shows_all_table_7_2_kpis_and_trend`, `test_manager_kpi_report_and_csv_pdf_exports` |
| FR-31 Filters by date, category, technician | `compute_kpi_report(date_from, date_to, category_id, technician_id)` | `test_manager_kpi_report_and_csv_pdf_exports` |
| FR-32 Export PDF / CSV | `render_kpi_csv`, `render_kpi_pdf` | `test_manager_kpi_report_and_csv_pdf_exports` |
| FR-38, FR-46 Monthly trend, last 6 months | `compute_monthly_trend`, `TREND_CODES` | `test_monthly_trend_covers_last_six_months` |
| FR-47 Green / amber (within 10%) / red against target | `evaluate_status` | `test_kpi_colours_follow_targets` |
| NFR-14 KPI values equal the hand calculation to one decimal | `compute_kpi_report` | `test_kpis_match_hand_calculation` (5-ticket set, hand calculation in the test file) |

## 4. Audit trail (SRS 3.9 AuditLog, FR-14, ISO 9001:2015 clause 7.5.3)

See SDD Section 4.3 (`docs/sdd/4.3-audit-log.md`) for the full design.

| Requirement | Design element | Verified by |
|---|---|---|
| FR-14 Record actor, time, action type, old and new value of each change | `tickets.models.AuditLog` (`action`, `action_for_field`); `log_ticket_change`, `log_change_request`, `_log_action_change` | `test_assignment_and_status_changes_write_audit_entries`, `test_unchanged_fields_are_not_logged`, `test_action_type_is_recorded_for_each_entry` |
| SRS 3.9 "never edited" | `AuditLog.save` / `delete`; `AuditLogQuerySet`; `AuditLogAdmin` permissions | `test_audit_entry_cannot_be_updated_or_deleted`, `test_admin_has_no_add_change_or_delete_for_audit_log` |

## 4b. SLA at-risk warning, breaches and escalation (SRS 3.3, ISO 9001:2015 clauses 8.5.1, 10.2)

| Requirement | Design element | Verified by |
|---|---|---|
| FR-19 Mark a ticket at risk and notify the technician at 80 % of the resolution time | `sla.models.SLAAtRisk`; `sla.services.flag_at_risk_tickets`; badge in `ticket_list.html` and `ticket_detail.html` | TC-30 – TC-33 |
| FR-20 Breach record when a response or resolution deadline passes | `sla.models.SLABreach`; `sla.services.check_sla_breaches`; `check_sla_breaches` command | TC-25 – TC-28 |
| FR-21 Escalate a breach to the service desk manager | `SLABreach.escalated_to` / `escalated_at`; `get_escalation_manager` | TC-25 |

## 5. Documented procedures (SRS 3.8 and 8, ISO 9001:2015 clause 7.5)

| Requirement | Design element | Verified by |
|---|---|---|
| FR-49 Procedures readable by all staff | `quality.models.Procedure`; `procedure_list`, `procedure_detail` | TC-21 `test_staff_can_read_procedures_but_end_user_forbidden` |
| FR-50 Version history with author, approval date and change note | `procedure_publish` (new version, old one archived) | TC-22 `test_admin_can_publish_new_procedure_version_and_history_is_kept` |
| FR-51 Procedure links on ticket, change and corrective action pages | `Category.procedure_code`; links in the detail and list templates | TC-23 `test_procedure_links_appear_on_ticket_change_and_corrective_action_pages` |
| SRS section 8: content of PR-01 to PR-06 | Seed in `quality/migrations/0001_initial.py`; version 2 of PR-01, PR-03, PR-05, PR-06 in `0004_procedures_v2_align_srs.py` | `test_current_procedure_contains_srs_step`, `test_revised_procedures_keep_version_1_as_archive` |

## 6. Demo and test data

| Requirement | Design element | Verified by |
|---|---|---|
| PLN-07 Deterministic demo data (users, categories, incidents, surveys) | `seed_demo_data` command | `test_seed_demo_data_creates_users_categories_and_tickets`, `test_seed_demo_data_is_repeatable_and_users_can_log_in` |

## 7. ISO 9001:2015 clause mapping (SRS Table 7.1)

Each clause is supported by a feature that produces evidence an auditor can check in the running system.

| ISO 9001 clause | Feature in the system | Evidence in the system | Requirements | Verified by |
|---|---|---|---|---|
| 7.5 Documented information | Procedures PR-01 to PR-06 with version history; audit trail | Procedure versions with change notes; AuditLog entries | FR-14, FR-49, FR-50 | TC-20 – TC-22, `tickets/test_audit_log.py`, `quality/test_procedures_srs.py` |
| 8.2.1 Customer communication | "My tickets" list, comments, status on the ticket page | Ticket page visible to the end user | FR-11, FR-12 | TC-11, TC-12 |
| 8.5.1 Control of service provision | Ticket lifecycle, role permissions, SLA policies, at-risk warnings, breaches and escalation, PR-01, PR-02 | Allowed transitions, SLA deadlines, at-risk flags and breach records | FR-03, FR-10, FR-17 – FR-21 | TC-13, TC-17 – TC-19, TC-25 – TC-33, `accounts/tests.py` |
| 8.5.6 Control of changes | Change types, approval, back-out plan, result, PR-03 | Change requests with approver, result and audit trail | FR-24 – FR-26, FR-33, FR-35 | TC-15, TC-16 |
| 9.1.1 Monitoring and measurement | KPI targets (Table 7.2) and dashboard with target colours | KPI report page and CSV/PDF export | FR-30, FR-31, FR-47 | TC-24, `quality/test_kpi_nfr14.py` |
| 9.1.2 Customer satisfaction | Three-question survey, low-rating review, PR-04 | Survey answers; averages per technician, category, question | FR-27 – FR-29, FR-37, FR-39 | `quality/test_surveys.py` |
| 9.1.3 Analysis and evaluation | Filters, 6-month trends, export, PR-06 | Trend table, exported KPI report | FR-31, FR-32, FR-38, FR-46 | TC-24, `test_monthly_trend_covers_last_six_months` |
| 9.3 Management review | Monthly KPI review (PR-06) | Exported report; minutes stored as the review record (outside the system, see SRS 9.2) | FR-32, FR-46 | TC-24 |
| 10.2 Nonconformity and corrective action | Corrective actions with root cause and verification, automatic actions for failed changes and breach patterns, PR-05 | Corrective action records with Verified status and audit trail | FR-40 – FR-45 | `quality/test_corrective_actions.py`, `quality/test_fr44_auto_corrective_action.py`, TC-29, TC-34 |
| 10.3 Continual improvement | Low-rating review, KPI trends, closure rate | Trend table, corrective action closure rate KPI | FR-29, FR-46, FR-48 | `test_closure_rate_counts_only_actions_done_by_due_date`, `quality/test_surveys.py` |

With PR #8, every clause in this table is supported by implemented and tested features, including SLA at-risk warnings, breach records and escalation (FR-19 – FR-21) and both parts of FR-44.

## 8. Test case IDs from the progress reports

The test functions below carry a `# TC-xx` comment in the code.

| TC ID | Report | Test | File | Requirement |
|---|---|---|---|---|
| TC-09 | 3 (WP-18) | `test_create_ticket_with_attachment_and_audit_log` | `tickets/tests.py` | FR-06, FR-14 |
| TC-10 | 3 (WP-18) | `test_attachment_size_limit_10mb` | `tickets/tests.py` | Attachment 10 MB limit (SRS 3.9) |
| TC-11 | 3 (WP-18) | `test_end_user_sees_only_own_tickets_and_cannot_view_others` | `tickets/tests.py` | FR-11, NFR-02 |
| TC-12 | 3 (WP-18) | `test_internal_notes_hidden_from_end_user` | `tickets/tests.py` | FR-12 |
| TC-13 | 3 (WP-18) | `test_status_transitions_and_audit_trail` | `tickets/tests.py` | FR-10, FR-14 |
| TC-14 | 3 (WP-18) | `test_reopen_within_7_days_and_blocked_after_7_days` | `tickets/tests.py` | 7-day reopen rule |
| TC-15 | 4 (WP-22) | `test_end_user_cannot_access_change_requests` | `tickets/tests.py` | NFR-02 |
| TC-16 | 4 (WP-22) | `test_change_request_full_lifecycle_and_audit_trail` | `tickets/tests.py` | Change management, FR-14 |
| TC-17 | 4 (WP-22) | `test_default_sla_policies_seeded` | `sla/tests.py` | SLA rules (SRS 6.2) |
| TC-18 | 4 (WP-22) | `test_non_admin_blocked_from_sla_policies` | `sla/tests.py` | NFR-02 |
| TC-19 | 4 (WP-22) | `test_admin_updates_sla_policy_applies_only_to_new_tickets` | `sla/tests.py` | RSK-13, NFR-06 |
| TC-20 | 5 (WP-26) | `test_seed_procedures_and_kpi_targets_present` | `quality/tests.py` | FR-49, Table 7.2 |
| TC-21 | 5 (WP-26) | `test_staff_can_read_procedures_but_end_user_forbidden` | `quality/tests.py` | FR-49, NFR-02 |
| TC-22 | 5 (WP-26) | `test_admin_can_publish_new_procedure_version_and_history_is_kept` | `quality/tests.py` | FR-50 |
| TC-23 | 5 (WP-26) | `test_procedure_links_appear_on_ticket_change_and_corrective_action_pages` | `quality/tests.py` | FR-51 |
| TC-24 | 5 (WP-26) | `test_manager_kpi_report_and_csv_pdf_exports` | `quality/tests.py` | FR-30 – FR-32 |
| TC-25 – TC-29 | PR #6 | SLA breach, escalation and breach-rule tests | `sla/tests.py` | FR-20, FR-21, FR-44 |
| TC-30 – TC-34 | PR #8 | At-risk warning and per-category breach rule | `sla/test_fr19_and_category_rule.py` | FR-19, FR-44 |

FR numbers in this document follow the SRS. The progress reports use a different numbering for some groups (for example "FR-26 to FR-29" for corrective actions in Report 4); the SRS numbers are the reference.
