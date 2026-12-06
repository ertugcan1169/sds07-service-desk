from django.urls import path

from . import views

app_name = "tickets"

urlpatterns = [
    path("", views.ticket_list, name="ticket_list"),
    path("create/", views.ticket_create, name="ticket_create"),
    path("<int:pk>/", views.ticket_detail, name="ticket_detail"),
    path("<int:pk>/comment/", views.ticket_add_comment, name="ticket_add_comment"),
    path("<int:pk>/attachment/", views.ticket_add_attachment, name="ticket_add_attachment"),
    path("<int:pk>/update/", views.ticket_update, name="ticket_update"),
    path("<int:pk>/reopen/", views.ticket_reopen, name="ticket_reopen"),
    path("<int:pk>/close/", views.ticket_confirm_close, name="ticket_confirm_close"),
    path("categories/", views.category_list, name="category_list"),
    path("categories/create/", views.category_create, name="category_create"),
    path("categories/<int:pk>/edit/", views.category_edit, name="category_edit"),
    path("changes/", views.change_list, name="change_list"),
    path("changes/create/", views.change_create, name="change_create"),
    path("changes/<int:pk>/", views.change_detail, name="change_detail"),
    path("changes/<int:pk>/decide/", views.change_decide, name="change_decide"),
    path("changes/<int:pk>/implement/", views.change_implement, name="change_implement"),
    path("changes/<int:pk>/review/", views.change_review, name="change_review"),
]
