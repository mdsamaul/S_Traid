from django.urls import path
from . import views

urlpatterns = [
    path('upload/', views.upload_pdf, name='upload_pdf'),
    path('list/', views.list_pdfs, name='list_pdfs'),
    path('<int:doc_id>/delete/', views.delete_pdf, name='delete_pdf'),
]
