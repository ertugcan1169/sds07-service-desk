# SDD Traceability Matrix – Quality Module and Audit Trail

**Project:** SDS-07 IT Service Desk and Process Tracking System
**Standards:** IEEE 1016-2009 (design traceability), IEEE 829-2008 (test cases)
**Owner:** Emine Esra Çiçek
**Scope:** requirements owned by Esra (SRS 3.5, 3.6, 3.7, 7.2, AuditLog in 3.9, NFR-14), plus the test case IDs TC-09 to TC-19 named in Progress Reports 3 and 4.

Each row traces a requirement to the design elements that implement it and to the automated tests that verify it. Paths are relative to the repository root. Test names point to `pytest` functions.

## 1. Corrective actions (SRS 3.7, ISO 9001:2015 clause 10.2)

| Requirement | Design element (model / view / template) | Verified by |
|---|---|---|
| FR-40 Create a corrective action from a breach, low rating, failed change or on its own | `quality.models.CorrectiveAction.Source`; `quality.views.corrective_action_create`; `CorrectiveActionCreateForm`; `corrective_action_form.html`; low-rating link in `satisfaction_results.html` | `test_manager_creates_corrective_action`, `test_only_manager_can_open_create_page`, `test_results_show_low_ratings_and_averages` |
| FR-41 Record source, problem, root cause, planned action, owner, due date | `CorrectiveAction` fields; `corrective_action_update`; `CorrectiveActionAnalysisForm` | `test_full_lifecycle_open_to_verified` |
| FR-42 Open → In Progress → Done → Verified; only the manager verifies; manager can reopen with a note | `CorrectiveAction.ALLOWED_TRANSITIONS`, `check_transition`, `apply_transition`; `corrective_action_status` | `test_full_lifecycle_open_to_verified`, `test_status_cannot_skip_steps`, `test_manager_reopens_done_action_only_with_note`, `test_other_technician_cannot_change_action` |
| FR-43 Highlight overdue actions | `CorrectiveAction.is_overdue`; overdue filter and red rows in `corrective_action_list.html` | `test_overdue_actions_are_highlighted_and_filterable` |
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

## 5. Demo and test data

| Requirement | Design element | Verified by |
|---|---|---|
| PLN-07 Deterministic demo data (users, categories, incidents, surveys) | `seed_demo_data` command | `test_seed_demo_data_creates_users_categories_and_tickets`, `test_seed_demo_data_is_repeatable_and_users_can_log_in` |

## 6. Test case IDs from the progress reports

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

FR numbers in sections 1–4 follow the SRS. The progress reports use a different numbering for some groups (for example "FR-26 to FR-29" for corrective actions in Report 4); the SRS numbers are the reference.
