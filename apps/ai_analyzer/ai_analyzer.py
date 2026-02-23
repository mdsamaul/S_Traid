"""
ai_analyzer.py
==============
Core prediction engine that:
  1. Reads last N candles from DB (real captured data)
  2. Loads PDF patterns from DB
  3. Scores all signals with weighted system
  4. Generates future 3-4 candle predictions with UP/DOWN probability
  5. Each future candle has individual probability + estimated OHLC
"""
import random
import logging
import math
from typing import Dict, List, Tuple, Optional
from datetime import datetime

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════════
#  SIGNAL WEIGHTS
# ════════════════════════════════════════════════════════════════════════

WEIGHTS = {
    # RSI signals
    'rsi_extreme_oversold': +0.35,   # < 20
    'rsi_oversold': +0.25,           # 20-30
    'rsi_mild_oversold': +0.10,      # 30-40
    'rsi_neutral': 0.0,              # 40-60
    'rsi_mild_overbought': -0.10,    # 60-70
    'rsi_overbought': -0.25,         # 70-80
    'rsi_extreme_overbought': -0.35, # > 80

    # MACD
    'macd_strong_positive': +0.20,   # > 0.5
    'macd_positive': +0.12,          # 0 to 0.5
    'macd_negative': -0.12,          # -0.5 to 0
    'macd_strong_negative': -0.20,   # < -0.5

    # Visual candle colors
    'recent_bullish_colors': +0.18,
    'recent_bearish_colors': -0.18,

    # Trend
    'uptrend': +0.15,
    'downtrend': -0.15,
    'sideways': 0.0,

    # Price momentum (% change)
    'strong_up': +0.22,    # > +3%
    'moderate_up': +0.12,  # +1% to +3%
    'slight_up': +0.05,
    'slight_down': -0.05,
    'moderate_down': -0.12,
    'strong_down': -0.22,

    # Candle sequence (last 3 candles)
    '3_green_in_row': +0.20,
    '3_red_in_row': -0.20,
    '2_green_in_row': +0.10,
    '2_red_in_row': -0.10,
    'green_after_long_red': +0.15,  # Reversal signal
    'red_after_long_green': -0.15,

    # PDF pattern matching
    'pdf_bullish_strong': +0.20,
    'pdf_bullish_weak': +0.10,
    'pdf_bearish_strong': -0.20,
    'pdf_bearish_weak': -0.10,
}


# ════════════════════════════════════════════════════════════════════════
#  CANDLE SEQUENCE ANALYSIS
# ════════════════════════════════════════════════════════════════════════

def analyze_candle_sequence(candles: List[Dict]) -> Tuple[List[str], float]:
    """
    Analyze last N candles for sequential patterns
    Returns (signals_found, cumulative_score)
    """
    signals = []
    score = 0.0

    if len(candles) < 2:
        return signals, score

    # Determine direction of each recent candle
    directions = []
    for c in candles[-6:]:  # Last 6 candles
        op = c.get('open') or c.get('open_price')
        cl = c.get('close') or c.get('close_price')
        if op is not None and cl is not None:
            directions.append('green' if cl >= op else 'red')

    if not directions:
        return signals, score

    # Count consecutive same-direction candles from end
    last = directions[-1]
    streak = 1
    for d in reversed(directions[:-1]):
        if d == last:
            streak += 1
        else:
            break

    # Check for reversal patterns
    if len(directions) >= 2:
        if directions[-1] == 'green' and directions[-2] == 'red':
            # After red, now green = potential reversal
            if streak >= 3 and directions[-4] if len(directions) >= 4 else False:
                signals.append('green_after_long_red')
                score += WEIGHTS['green_after_long_red']
        elif directions[-1] == 'red' and directions[-2] == 'green':
            if streak >= 3:
                signals.append('red_after_long_green')
                score += WEIGHTS['red_after_long_green']

    # Streak signals
    if streak >= 3 and last == 'green':
        signals.append('3_green_in_row')
        score += WEIGHTS['3_green_in_row']
    elif streak >= 3 and last == 'red':
        signals.append('3_red_in_row')
        score += WEIGHTS['3_red_in_row']
    elif streak == 2 and last == 'green':
        signals.append('2_green_in_row')
        score += WEIGHTS['2_green_in_row']
    elif streak == 2 and last == 'red':
        signals.append('2_red_in_row')
        score += WEIGHTS['2_red_in_row']

    return signals, score


# ════════════════════════════════════════════════════════════════════════
#  RSI / MACD SIGNALS
# ════════════════════════════════════════════════════════════════════════

def score_rsi(rsi: Optional[float]) -> Tuple[str, float]:
    if rsi is None:
        return 'rsi_neutral', 0.0
    if rsi < 20:
        return 'rsi_extreme_oversold', WEIGHTS['rsi_extreme_oversold']
    elif rsi < 30:
        return 'rsi_oversold', WEIGHTS['rsi_oversold']
    elif rsi < 40:
        return 'rsi_mild_oversold', WEIGHTS['rsi_mild_oversold']
    elif rsi < 60:
        return 'rsi_neutral', 0.0
    elif rsi < 70:
        return 'rsi_mild_overbought', WEIGHTS['rsi_mild_overbought']
    elif rsi < 80:
        return 'rsi_overbought', WEIGHTS['rsi_overbought']
    else:
        return 'rsi_extreme_overbought', WEIGHTS['rsi_extreme_overbought']


def score_macd(macd: Optional[float], signal: Optional[float] = None) -> Tuple[str, float]:
    if macd is None:
        return 'macd_neutral', 0.0

    # Use crossover if signal available
    if signal is not None:
        diff = macd - signal
        if diff > 0.1:
            return 'macd_strong_positive', WEIGHTS['macd_strong_positive']
        elif diff > 0:
            return 'macd_positive', WEIGHTS['macd_positive']
        elif diff > -0.1:
            return 'macd_negative', WEIGHTS['macd_negative']
        else:
            return 'macd_strong_negative', WEIGHTS['macd_strong_negative']

    if macd > 0.5:
        return 'macd_strong_positive', WEIGHTS['macd_strong_positive']
    elif macd > 0:
        return 'macd_positive', WEIGHTS['macd_positive']
    elif macd > -0.5:
        return 'macd_negative', WEIGHTS['macd_negative']
    else:
        return 'macd_strong_negative', WEIGHTS['macd_strong_negative']


def score_momentum(percentages: List[float]) -> Tuple[str, float]:
    if not percentages:
        return 'neutral', 0.0
    sig = max(percentages, key=abs)
    if sig > 3:
        return 'strong_up', WEIGHTS['strong_up']
    elif sig > 1:
        return 'moderate_up', WEIGHTS['moderate_up']
    elif sig > 0:
        return 'slight_up', WEIGHTS['slight_up']
    elif sig > -1:
        return 'slight_down', WEIGHTS['slight_down']
    elif sig > -3:
        return 'moderate_down', WEIGHTS['moderate_down']
    else:
        return 'strong_down', WEIGHTS['strong_down']


# ════════════════════════════════════════════════════════════════════════
#  PDF PATTERN MATCHING
# ════════════════════════════════════════════════════════════════════════

def match_pdf_patterns(chart_data: Dict, recent_candles: List[Dict]) -> Tuple[List[Dict], float]:
    """Match chart state against stored PDF patterns"""
    from apps.pdf_parser.pdf_parser import get_patterns_for_analysis

    patterns_db = get_patterns_for_analysis()
    if patterns_db['total'] == 0:
        return [], 0.0

    matched = []
    total_score = 0.0

    # Build search corpus from chart data
    search_text = ' '.join([
        chart_data.get('raw_ocr_text', ''),
        chart_data.get('trend', {}).get('trend', ''),
        chart_data.get('color_analysis', {}).get('recent_dominant', ''),
    ]).lower()

    for ptype in ['bullish', 'bearish']:
        for p in patterns_db[ptype]:
            keywords = p.get('keywords', [])
            conf = p.get('confidence_weight', 0.5)

            kw_hits = sum(1 for kw in keywords if kw.lower() in search_text)

            # Also check recent candle directions
            if ptype == 'bullish' and chart_data.get('color_analysis', {}).get('recent_dominant') == 'bullish':
                kw_hits += 1
            elif ptype == 'bearish' and chart_data.get('color_analysis', {}).get('recent_dominant') == 'bearish':
                kw_hits += 1

            if kw_hits > 0:
                score_contrib = conf * 0.25 * (1 + kw_hits * 0.1)
                score_contrib = score_contrib if ptype == 'bullish' else -score_contrib

                matched.append({
                    'name': p['name'],
                    'type': ptype,
                    'confidence': conf,
                    'keywords_hit': kw_hits,
                    'is_visual': p.get('is_visual_pattern', False),
                    'contribution': round(score_contrib, 4),
                })
                total_score += score_contrib

    matched.sort(key=lambda x: abs(x['contribution']), reverse=True)
    return matched[:8], total_score


# ════════════════════════════════════════════════════════════════════════
#  FUTURE CANDLE GENERATION
# ════════════════════════════════════════════════════════════════════════

def generate_future_candles(
    base_price: float,
    up_prob: float,
    coin: str,
    num_candles: int = 4,
    timeframe: str = '1m'
) -> List[Dict]:
    """
    Generate N future candle predictions with individual probabilities
    Each candle builds on the previous (compounding probabilities)
    """
    candles = []
    price = base_price

    # Volatility by coin and timeframe
    vol_map = {
        'BTC': {'1m': 0.0008, '5m': 0.0018, '15m': 0.004, '30m': 0.007, '1h': 0.012},
        'ETH': {'1m': 0.0010, '5m': 0.0022, '15m': 0.005, '30m': 0.008, '1h': 0.015},
    }
    vol = vol_map.get(coin, vol_map['BTC']).get(timeframe, 0.001)

    for i in range(num_candles):
        # Each subsequent candle has slightly decaying confidence
        decay = 0.85 ** i
        candle_up_prob = 50 + (up_prob - 50) * decay
        candle_down_prob = 100 - candle_up_prob

        # Add small random variation per candle
        noise = (random.random() - 0.5) * 8
        candle_up_prob = max(10, min(90, candle_up_prob + noise))
        candle_down_prob = 100 - candle_up_prob

        # Generate OHLC
        direction = 1 if candle_up_prob > candle_down_prob else -1
        body_pct = vol * (0.5 + random.random() * 0.8)
        wick_pct = vol * (0.2 + random.random() * 0.4)

        open_p = price
        close_p = price * (1 + direction * body_pct)
        high_p = max(open_p, close_p) * (1 + wick_pct)
        low_p = min(open_p, close_p) * (1 - wick_pct)

        candles.append({
            'candle_num': i + 1,
            'label': f"Candle +{i+1}",
            'open': round(open_p, 2),
            'high': round(high_p, 2),
            'low': round(low_p, 2),
            'close': round(close_p, 2),
            'up_probability': round(candle_up_prob, 1),
            'down_probability': round(candle_down_prob, 1),
            'direction': 'UP' if candle_up_prob > 50 else 'DOWN',
            'confidence': round(abs(candle_up_prob - 50) * decay / 50, 3),
        })

        price = close_p  # Next candle opens where this one closed

    return candles


# ════════════════════════════════════════════════════════════════════════
#  PROBABILITY CONVERSION
# ════════════════════════════════════════════════════════════════════════

def score_to_prob(score: float) -> Tuple[float, float]:
    """Convert cumulative score to UP/DOWN probability"""
    score = max(-1.0, min(1.0, score))
    up = 1 / (1 + math.exp(-score * 4.5))  # Sigmoid
    noise = (random.random() - 0.5) * 0.025
    up = max(0.08, min(0.92, up + noise))
    return round(up * 100, 1), round((1 - up) * 100, 1)


# ════════════════════════════════════════════════════════════════════════
#  REASONING TEXT
# ════════════════════════════════════════════════════════════════════════

def build_reasoning(
    coin: str, signals: List[Tuple], matched_patterns: List[Dict],
    up_prob: float, future_candles: List[Dict]
) -> str:
    parts = [f"{'▲ BULLISH' if up_prob > 50 else '▼ BEARISH'} ({up_prob:.1f}% UP)"]

    for cat, name, _ in signals:
        if 'rsi' in name and 'neutral' not in name:
            parts.append(f"RSI: {name.replace('_', ' ')}")
        elif 'macd' in name and 'neutral' not in name:
            parts.append(f"MACD: {name.replace('_', ' ')}")
        elif 'color' in name or 'trend' in name:
            parts.append(f"Chart: {name.replace('_', ' ')}")
        elif 'streak' in name or 'in_row' in name or 'reversal' in name:
            parts.append(f"Candle pattern: {name.replace('_', ' ')}")

    if matched_patterns:
        bull_p = [p['name'] for p in matched_patterns if p['type'] == 'bullish'][:2]
        bear_p = [p['name'] for p in matched_patterns if p['type'] == 'bearish'][:2]
        if bull_p:
            parts.append(f"PDF bullish: {', '.join(bull_p)}")
        if bear_p:
            parts.append(f"PDF bearish: {', '.join(bear_p)}")

    if future_candles:
        dir_seq = ' → '.join([f"C{c['candle_num']}:{c['direction']}" for c in future_candles])
        parts.append(f"Predicted: {dir_seq}")

    parts.append("⚠️ Not financial advice")
    return " | ".join(parts)


# ════════════════════════════════════════════════════════════════════════
#  MAIN ANALYSIS FUNCTION
# ════════════════════════════════════════════════════════════════════════

def run_analysis(coin: str, candle_id: Optional[int] = None) -> Dict:
    """
    Main analysis entry point:
    1. Load latest candle data from DB
    2. Score all signals
    3. Match PDF patterns
    4. Generate 4 future candle predictions
    5. Save & return result
    """
    from apps.core.models import CandleData, PredictionResult

    # ── Load recent candles ─────────────────────────────────────────────
    recent_qs = CandleData.objects.filter(coin=coin).order_by('-timestamp')[:20]
    recent_candles = list(reversed([{
        'open': c.open_price, 'high': c.high_price,
        'low': c.low_price, 'close': c.close_price,
        'rsi': c.rsi, 'macd': c.macd, 'macd_signal': c.macd_signal,
        'volume': c.volume, 'timeframe': c.timeframe,
        'raw_ocr_text': c.raw_ocr_text,
        'id': c.id,
    } for c in recent_qs]))

    # Latest candle data
    if candle_id:
        try:
            latest_candle_obj = CandleData.objects.get(id=candle_id)
        except CandleData.DoesNotExist:
            latest_candle_obj = recent_qs.first()
    else:
        latest_candle_obj = recent_qs.first()

    latest = recent_candles[-1] if recent_candles else {}

    # Build chart_data dict for pattern matching
    chart_data = {
        'raw_ocr_text': latest.get('raw_ocr_text', ''),
        'indicators': {
            'rsi': latest.get('rsi'),
            'macd': latest.get('macd'),
            'macd_signal': latest.get('macd_signal'),
        },
        'percentages': [],
        'color_analysis': {},
        'trend': {},
    }

    # ── Score signals ───────────────────────────────────────────────────
    total_score = 0.0
    signals = []

    # RSI
    rsi = latest.get('rsi')
    rsi_sig, rsi_w = score_rsi(rsi)
    signals.append(('rsi', rsi_sig, rsi_w))
    total_score += rsi_w

    # MACD
    macd_sig, macd_w = score_macd(latest.get('macd'), latest.get('macd_signal'))
    signals.append(('macd', macd_sig, macd_w))
    total_score += macd_w

    # Candle sequence
    seq_signals, seq_score = analyze_candle_sequence(recent_candles)
    for ss in seq_signals:
        signals.append(('sequence', ss, WEIGHTS.get(ss, 0)))
    total_score += seq_score

    # ── PDF patterns ────────────────────────────────────────────────────
    matched_patterns, pattern_score = match_pdf_patterns(chart_data, recent_candles)
    total_score += pattern_score

    # ── Convert to probability ──────────────────────────────────────────
    up_prob, down_prob = score_to_prob(total_score)

    # ── Generate future candles ─────────────────────────────────────────
    base_price = (latest.get('close') or 65000.0 if coin == 'BTC' else 3500.0)
    timeframe = latest.get('timeframe', '1m')
    future_candles = generate_future_candles(
        base_price=base_price,
        up_prob=up_prob,
        coin=coin,
        num_candles=4,
        timeframe=timeframe,
    )

    # ── Build reasoning ─────────────────────────────────────────────────
    reasoning = build_reasoning(coin, signals, matched_patterns, up_prob, future_candles)
    confidence = abs(up_prob - 50) / 50

    # ── Save to DB ──────────────────────────────────────────────────────
    pred = PredictionResult.objects.create(
        coin=coin,
        current_price=base_price,
        current_rsi=rsi,
        current_macd=latest.get('macd'),
        future_candles=future_candles,
        up_probability=up_prob,
        down_probability=down_prob,
        confidence=confidence,
        reasoning=reasoning,
        patterns_matched=matched_patterns,
        based_on_candle=latest_candle_obj,
    )

    return {
        'prediction_id': pred.id,
        'coin': coin,
        'up_probability': up_prob,
        'down_probability': down_prob,
        'direction': 'UP' if up_prob > down_prob else 'DOWN',
        'confidence': round(confidence * 100, 1),
        'reasoning': reasoning,
        'future_candles': future_candles,
        'patterns_matched': matched_patterns,
        'signals': [{'cat': s[0], 'name': s[1], 'weight': s[2]} for s in signals],
        'current_price': base_price,
        'timestamp': pred.created_at.isoformat(),
    }
