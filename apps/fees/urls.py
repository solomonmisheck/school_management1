from django.urls import path

from . import views

urlpatterns = [
    path("", views.fees_home, name="fees_home"),
    path("structure/", views.structure, name="fee_structure"),
    path("structure/add/", views.structure_add, name="fee_structure_add"),
    path("structure/copy/", views.structure_copy, name="fee_structure_copy"),
    path("structure/<int:pk>/", views.structure_edit, name="fee_structure_edit"),
    path("invoices/", views.invoice_list, name="invoice_list"),
    path("invoices/generate/", views.invoice_generate, name="invoice_generate"),
    path("invoices/<int:pk>/", views.invoice_detail, name="invoice_detail"),
    path("payments/", views.payment_list, name="payment_list"),
    path("payments/new/", views.payment_create, name="payment_create"),
    path("payments/<int:pk>/void/", views.payment_void, name="payment_void"),
    path("receipts/<int:pk>/", views.receipt, name="receipt"),
    path("statement/<int:student_id>/", views.student_statement, name="statement"),
    path("balances/", views.balance_list, name="balance_list"),
]
