from django.contrib import admin
from .models import PDFDocument, ExtractedPattern, CandleData, PredictionResult

@admin.register(PDFDocument)
class PDFAdmin(admin.ModelAdmin):
    list_display = ['name', 'pattern_count', 'image_count', 'processed', 'uploaded_at']

@admin.register(ExtractedPattern)
class PatternAdmin(admin.ModelAdmin):
    list_display = ['name', 'pattern_type', 'confidence_weight', 'is_visual_pattern']

@admin.register(CandleData)
class CandleAdmin(admin.ModelAdmin):
    list_display = ['coin', 'timestamp', 'open_price', 'close_price', 'direction', 'rsi']

@admin.register(PredictionResult)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ['coin', 'up_probability', 'down_probability', 'direction', 'confidence', 'created_at']
