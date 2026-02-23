from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('apps.dashboard.urls')),
    path('api/pdf/', include('apps.pdf_parser.urls')),
    path('api/capture/', include('apps.screen_capture.urls')),
    path('api/ai/', include('apps.ai_analyzer.urls')),
] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
