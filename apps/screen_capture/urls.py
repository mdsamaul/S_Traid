from django.urls import path
from . import views

urlpatterns = [
    path('webcam/', views.capture_webcam, name='capture_webcam'),
    path('screen/', views.capture_screen, name='capture_screen'),
    path('upload/', views.upload_chart_image, name='upload_chart_image'),
    path('candles/', views.recent_candles, name='recent_candles'),
]
