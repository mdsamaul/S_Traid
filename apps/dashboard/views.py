import logging
from django.shortcuts import render
from django.http import JsonResponse
from apps.core.models import PredictionResult, CandleData, PDFDocument, ExtractedPattern

logger = logging.getLogger(__name__)


def dashboard(request):
    context = {
        'total_pdfs': PDFDocument.objects.count(),
        'total_patterns': ExtractedPattern.objects.count(),
        'total_predictions': PredictionResult.objects.count(),
        'total_candles': CandleData.objects.count(),
    }
    return render(request, 'dashboard/index.html', context)


def live_data(request):
    """Aggregated live data for frontend polling"""
    data = {'predictions': {}, 'candles': {}, 'patterns': {}, 'history': {}}

    # Latest predictions per coin
    for coin in ['BTC', 'ETH']:
        try:
            p = PredictionResult.objects.filter(coin=coin).latest('created_at')
            data['predictions'][coin] = {
                'up': p.up_probability,
                'down': p.down_probability,
                'direction': p.direction,
                'confidence': round(p.confidence * 100, 1),
                'reasoning': p.reasoning[:300],
                'future_candles': p.future_candles,
                'current_price': p.current_price,
                'current_rsi': p.current_rsi,
                'time': p.created_at.strftime('%H:%M:%S'),
                'patterns_count': len(p.patterns_matched) if p.patterns_matched else 0,
            }
        except PredictionResult.DoesNotExist:
            data['predictions'][coin] = {
                'up': 50, 'down': 50, 'direction': 'NEUTRAL',
                'confidence': 0, 'reasoning': 'Upload PDF & chart screenshot to start',
                'future_candles': [], 'current_price': None, 'current_rsi': None,
                'time': None, 'patterns_count': 0,
            }

    # Recent candles per coin (for live chart)
    for coin in ['BTC', 'ETH']:
        qs = CandleData.objects.filter(coin=coin).order_by('-timestamp')[:30]
        data['candles'][coin] = [{
            'time': c.timestamp.strftime('%H:%M:%S'),
            'open': c.open_price,
            'high': c.high_price,
            'low': c.low_price,
            'close': c.close_price,
            'volume': c.volume,
            'rsi': c.rsi,
            'macd': c.macd,
            'direction': c.direction,
        } for c in reversed(list(qs))]

    # Prediction probability history
    for coin in ['BTC', 'ETH']:
        qs = PredictionResult.objects.filter(coin=coin).order_by('-created_at')[:30]
        data['history'][coin] = [{
            'time': p.created_at.strftime('%H:%M:%S'),
            'up': p.up_probability,
            'down': p.down_probability,
        } for p in reversed(list(qs))]

    # Pattern stats
    data['patterns'] = {
        'total': ExtractedPattern.objects.count(),
        'bullish': ExtractedPattern.objects.filter(pattern_type='bullish').count(),
        'bearish': ExtractedPattern.objects.filter(pattern_type='bearish').count(),
        'neutral': ExtractedPattern.objects.filter(pattern_type='neutral').count(),
        'visual': ExtractedPattern.objects.filter(is_visual_pattern=True).count(),
    }

    return JsonResponse(data)
