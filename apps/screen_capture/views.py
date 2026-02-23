import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.conf import settings
from apps.core.models import CandleData, ScreenCapture
from .screen_capture import (
    capture_from_webcam, capture_screenshot, analyze_frame,
    process_uploaded_image, save_frame
)

logger = logging.getLogger(__name__)


def _save_candle(chart_data: Dict, coin: str, frame_path: str = None) -> CandleData:
    """Save extracted chart data as CandleData"""
    from apps.core.models import CandleData
    
    ohlc = chart_data.get('ohlc', {})
    ind = chart_data.get('indicators', {})
    prices = chart_data.get('prices', [])

    # Use OHLC if available, else estimate from prices
    open_p = ohlc.get('open') or (prices[0] if len(prices) > 0 else None)
    close_p = ohlc.get('close') or (prices[1] if len(prices) > 1 else prices[0] if prices else None)
    high_p = ohlc.get('high') or (max(prices[:4]) if prices else None)
    low_p = ohlc.get('low') or (min(prices[:4]) if prices else None)

    kwargs = dict(
        coin=coin,
        open_price=open_p,
        high_price=high_p,
        low_price=low_p,
        close_price=close_p,
        volume=ind.get('volume'),
        rsi=ind.get('rsi'),
        macd=ind.get('macd'),
        macd_signal=ind.get('macd_signal'),
        timeframe=chart_data.get('timeframe', '1m'),
        raw_ocr_text=chart_data.get('raw_ocr_text', '')[:2000],
    )

    if frame_path:
        rel = frame_path.replace(str(settings.MEDIA_ROOT) + '/', '')
        kwargs['frame_image'] = rel

    return CandleData.objects.create(**kwargs)


def _chart_data_response(chart_data: Dict, candle: CandleData = None) -> Dict:
    ind = chart_data.get('indicators', {})
    color = chart_data.get('color_analysis', {})
    trend = chart_data.get('trend', {})
    return {
        'coin': chart_data.get('coin'),
        'current_price': chart_data.get('current_price'),
        'ohlc': chart_data.get('ohlc', {}),
        'rsi': ind.get('rsi'),
        'macd': ind.get('macd'),
        'volume': ind.get('volume'),
        'timeframe': chart_data.get('timeframe'),
        'percentages': chart_data.get('percentages', [])[:5],
        'candle_color': color.get('recent_dominant', 'unknown'),
        'trend': trend.get('trend', 'unknown'),
        'candle_id': candle.id if candle else None,
    }


# ─────────────────────────────────────────────────────────────────────────────
from typing import Dict

@csrf_exempt
@require_http_methods(["POST"])
def capture_webcam(request):
    """Capture frame from webcam (camera pointed at trading screen)"""
    try:
        body = json.loads(request.body) if request.body else {}
    except:
        body = {}

    camera_idx = body.get('camera', 0)
    coin = body.get('coin', 'BTC').upper()

    import cv2
    frame = capture_from_webcam(camera_idx)
    if frame is None:
        return JsonResponse({'error': 'Cannot access webcam. Check camera permissions.'}, status=400)

    frame_path = save_frame(frame, str(settings.SCREENSHOT_DIR))
    chart_data = analyze_frame(frame)

    # Auto-detect coin
    if chart_data.get('coin'):
        coin = chart_data['coin']

    candle = _save_candle(chart_data, coin, frame_path)

    return JsonResponse({
        'success': True,
        'chart_data': _chart_data_response(chart_data, candle),
    })


@csrf_exempt
@require_http_methods(["POST"])
def capture_screen(request):
    """Capture screenshot of trading app"""
    try:
        body = json.loads(request.body) if request.body else {}
    except:
        body = {}

    x = body.get('x', 0)
    y = body.get('y', 0)
    width = body.get('width')
    height = body.get('height')
    coin = body.get('coin', 'BTC').upper()

    frame = capture_screenshot(x, y, width, height)
    if frame is None:
        return JsonResponse({'error': 'Screenshot failed (headless mode). Use image upload instead.'}, status=400)

    frame_path = save_frame(frame, str(settings.SCREENSHOT_DIR))
    chart_data = analyze_frame(frame)
    if chart_data.get('coin'):
        coin = chart_data['coin']

    candle = _save_candle(chart_data, coin, frame_path)
    return JsonResponse({'success': True, 'chart_data': _chart_data_response(chart_data, candle)})


@csrf_exempt
@require_http_methods(["POST"])
def upload_chart_image(request):
    """Upload a chart screenshot for analysis"""
    if 'image' not in request.FILES:
        return JsonResponse({'error': 'No image provided'}, status=400)

    img = request.FILES['image']
    coin = request.POST.get('coin', 'BTC').upper()

    # Temporarily save
    import tempfile, os
    suffix = os.path.splitext(img.name)[1] or '.png'
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        for chunk in img.chunks():
            tmp.write(chunk)
        tmp_path = tmp.name

    try:
        chart_data = process_uploaded_image(tmp_path)
        if chart_data.get('coin'):
            coin = chart_data['coin']

        # Copy to media dir
        import shutil, cv2
        import numpy as np
        from .screen_capture import load_image_file
        frame = load_image_file(tmp_path)
        frame_path = None
        if frame is not None:
            frame_path = save_frame(frame, str(settings.SCREENSHOT_DIR))

        candle = _save_candle(chart_data, coin, frame_path)
        os.unlink(tmp_path)

        return JsonResponse({
            'success': True,
            'chart_data': _chart_data_response(chart_data, candle),
        })
    except Exception as e:
        logger.error(f"Upload error: {e}")
        import os
        try:
            os.unlink(tmp_path)
        except:
            pass
        return JsonResponse({'error': str(e)}, status=500)


def recent_candles(request):
    """Get recent candle history"""
    coin = request.GET.get('coin', 'BTC').upper()
    limit = int(request.GET.get('limit', 50))

    candles = CandleData.objects.filter(coin=coin).order_by('-timestamp')[:limit]
    data = []
    for c in reversed(list(candles)):
        data.append({
            'id': c.id,
            'time': c.timestamp.strftime('%H:%M:%S'),
            'open': c.open_price,
            'high': c.high_price,
            'low': c.low_price,
            'close': c.close_price,
            'volume': c.volume,
            'rsi': c.rsi,
            'macd': c.macd,
            'direction': c.direction,
        })
    return JsonResponse({'coin': coin, 'candles': data})
