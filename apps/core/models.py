from django.db import models


class PDFDocument(models.Model):
    name = models.CharField(max_length=255)
    file = models.FileField(upload_to='pdfs/')
    uploaded_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)
    pattern_count = models.IntegerField(default=0)
    # Store extracted images/graphs count from PDF
    image_count = models.IntegerField(default=0)
    
    def __str__(self):
        return self.name

    class Meta:
        ordering = ['-uploaded_at']


class ExtractedPattern(models.Model):
    TYPES = [
        ('bullish', 'Bullish'),
        ('bearish', 'Bearish'),
        ('neutral', 'Neutral'),
    ]
    document = models.ForeignKey(PDFDocument, on_delete=models.CASCADE, related_name='patterns')
    pattern_type = models.CharField(max_length=20, choices=TYPES)
    name = models.CharField(max_length=255)
    description = models.TextField()
    confidence_weight = models.FloatField(default=0.5)
    keywords = models.JSONField(default=list)
    # For graph/image patterns extracted from PDF
    is_visual_pattern = models.BooleanField(default=False)
    visual_description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.pattern_type.upper()}] {self.name}"


class CandleData(models.Model):
    """Stores real candle data captured from camera/screen"""
    coin = models.CharField(max_length=10, default='BTC')
    timestamp = models.DateTimeField(auto_now_add=True)
    open_price = models.FloatField(null=True)
    high_price = models.FloatField(null=True)
    low_price = models.FloatField(null=True)
    close_price = models.FloatField(null=True)
    volume = models.FloatField(null=True)
    rsi = models.FloatField(null=True)
    macd = models.FloatField(null=True)
    macd_signal = models.FloatField(null=True)
    timeframe = models.CharField(max_length=10, default='1m')
    # Raw frame data reference
    frame_image = models.ImageField(upload_to='screenshots/', null=True, blank=True)
    raw_ocr_text = models.TextField(blank=True)

    class Meta:
        ordering = ['-timestamp']
    
    @property
    def direction(self):
        if self.open_price and self.close_price:
            return 'UP' if self.close_price >= self.open_price else 'DOWN'
        return 'UNKNOWN'


class PredictionResult(models.Model):
    """Future candle predictions — stores 3-4 future candle predictions"""
    COINS = [('BTC', 'Bitcoin'), ('ETH', 'Ethereum')]
    
    coin = models.CharField(max_length=10, choices=COINS)
    created_at = models.DateTimeField(auto_now_add=True)
    # Current state when prediction was made
    current_price = models.FloatField(null=True)
    current_rsi = models.FloatField(null=True)
    current_macd = models.FloatField(null=True)
    # Future candle predictions (JSON list of 4 candles)
    future_candles = models.JSONField(default=list)
    # Overall direction prediction
    up_probability = models.FloatField(default=50.0)
    down_probability = models.FloatField(default=50.0)
    confidence = models.FloatField(default=0.0)
    reasoning = models.TextField(blank=True)
    patterns_matched = models.JSONField(default=list)
    # Reference to the candle data used
    based_on_candle = models.ForeignKey(CandleData, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ['-created_at']

    @property
    def direction(self):
        return 'UP' if self.up_probability > self.down_probability else 'DOWN'
class ScreenCapture(models.Model):
    image = models.ImageField(upload_to='screenshots/')
    captured_at = models.DateTimeField(auto_now_add=True)
    processed = models.BooleanField(default=False)