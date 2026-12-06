from django.urls import path

from . import views

app_name = "quality"

urlpatterns = [
    path("procedures/", views.procedure_list, name="procedure_list"),
    path("procedures/<str:code>/", views.procedure_detail, name="procedure_detail"),
    path("procedures/<str:code>/publish/", views.procedure_publish, name="procedure_publish"),
    path("reports/", views.kpi_report_view, name="kpi_report"),
    path("reports/export/csv/", views.kpi_export_csv, name="kpi_export_csv"),
    path("reports/export/pdf/", views.kpi_export_pdf, name="kpi_export_pdf"),
    path("corrective-actions/", views.corrective_action_list, name="corrective_action_list"),
    path("corrective-actions/new/", views.corrective_action_create, name="corrective_action_create"),
    path("corrective-actions/<int:pk>/", views.corrective_action_detail, name="corrective_action_detail"),
    path("corrective-actions/<int:pk>/update/", views.corrective_action_update, name="corrective_action_update"),
    path("corrective-actions/<int:pk>/status/", views.corrective_action_status, name="corrective_action_status"),
    path("surveys/ticket/<int:ticket_pk>/", views.survey_answer, name="survey_answer"),
    path("surveys/results/", views.satisfaction_results, name="satisfaction_results"),
]
