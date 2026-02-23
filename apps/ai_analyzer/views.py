import json
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from apps.core.models import PredictionResult
from .ai_analyzer import run_analysis
from .tasks import start_scheduler, stop_scheduler, get_status, prediction_job

logger = logging.getLogger(__name__)


@csrf_exempt
@require_http_methods(["POST"])
def predict_now(request):
    try:
        body = json.loads(request.body) if request.body else {}
    except:
        body = {}

    coins = body.get('coins', ['BTC', 'ETH'])
    candle_id = body.get('candle_id')

    results = {}
    for coin in [c.upper() for c in coins if c.upper() in ['BTC', 'ETH']]:
        try:
            results[coin] = run_analysis(coin, candle_id)
        except Exception as e:
            logger.error(f"Predict error {coin}: {e}")
            results[coin] = {'error': str(e)}

    return JsonResponse({'success': True, 'predictions': results})


def latest_predictions(request):
    """Get most recent prediction per coin"""
    out = {}
    for coin in ['BTC', 'ETH']:
        try:
            p = PredictionResult.objects.filter(coin=coin).latest('created_at')
            out[coin] = {
                'up_probability': p.up_probability,
                'down_probability': p.down_probability,
                'direction': p.direction,
                'confidence': round(p.confidence * 100, 1),
                'reasoning': p.reasoning,
                'future_candles': p.future_candles,
                'current_price': p.current_price,
                'current_rsi': p.current_rsi,
                'timestamp': p.created_at.isoformat(),
                'patterns_count': len(p.patterns_matched) if p.patterns_matched else 0,
            }
        except PredictionResult.DoesNotExist:
            out[coin] = {
                'up_probability': 50.0, 'down_probability': 50.0,
                'direction': 'NEUTRAL', 'confidence': 0,
                'reasoning': 'Upload PDF and chart screenshot to begin analysis',
                'future_candles': [],
                'current_price': None, 'current_rsi': None,
                'timestamp': None, 'patterns_count': 0,
            }
    return JsonResponse({'predictions': out})


def prediction_history(request):
    coin = request.GET.get('coin', 'BTC').upper()
    limit = int(request.GET.get('limit', 60))
    qs = PredictionResult.objects.filter(coin=coin).order_by('-created_at')[:limit]
    history = []
    for p in reversed(list(qs)):
        history.append({
            'time': p.created_at.strftime('%H:%M:%S'),
            'up': p.up_probability,
            'down': p.down_probability,
            'direction': p.direction,
            'price': p.current_price,
            'rsi': p.current_rsi,
        })
    return JsonResponse({'coin': coin, 'history': history})


@csrf_exempt
def scheduler(request):
    if request.method == 'POST':
        try:
            body = json.loads(request.body) if request.body else {}
        except:
            body = {}
        action = body.get('action', 'status')
        interval = int(body.get('interval', 30))

        if action == 'start':
            start_scheduler(interval)
        elif action == 'stop':
            stop_scheduler()
        elif action == 'run_now':
            prediction_job()

    return JsonResponse(get_status())
