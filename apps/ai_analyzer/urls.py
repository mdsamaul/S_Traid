from django.urls import path
from . import views

urlpatterns = [
    path('predict/', views.predict_now, name='predict_now'),
    path('latest/', views.latest_predictions, name='latest_predictions'),
    path('history/', views.prediction_history, name='prediction_history'),
    path('scheduler/', views.scheduler, name='scheduler'),
]
