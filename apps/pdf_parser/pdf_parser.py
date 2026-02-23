"""
pdf_parser.py
=============
Full PDF analysis:
  1. Text extraction → pattern classification
  2. Image/graph extraction from PDF → visual pattern analysis via OpenCV
  3. Table extraction → numerical data patterns
  4. All patterns fed into AI analyzer
"""
import re
import io
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Tuple, Optional

logger = logging.getLogger(__name__)

# ─── Keyword sets ─────────────────────────────────────────────────────────────
BULLISH_KW = [
    'bullish', 'uptrend', 'breakout', 'support bounce', 'buy signal',
    'golden cross', 'higher high', 'higher low', 'accumulation', 'hammer',
    'morning star', 'bullish engulfing', 'piercing line', 'three white soldiers',
    'cup and handle', 'ascending triangle', 'double bottom', 'inverse head',
    'rsi oversold', 'macd bullish cross', 'volume breakout', 'green candle',
    'close above', 'bounce', 'recovery', 'demand zone', 'long',
    'bullish divergence', 'doji reversal up', 'inside bar bullish',
]

BEARISH_KW = [
    'bearish', 'downtrend', 'breakdown', 'resistance reject', 'sell signal',
    'death cross', 'lower high', 'lower low', 'distribution', 'shooting star',
    'evening star', 'bearish engulfing', 'dark cloud cover', 'three black crows',
    'head and shoulders', 'descending triangle', 'double top', 'rsi overbought',
    'macd bearish cross', 'volume breakdown', 'red candle', 'close below',
    'rejection', 'supply zone', 'short', 'bearish divergence',
    'doji reversal down', 'inside bar bearish',
]

NEUTRAL_KW = [
    'consolidation', 'sideways', 'ranging', 'doji', 'inside bar',
    'equilibrium', 'channel', 'triangle', 'flag', 'pennant',
]

PATTERN_CONFIDENCE = {
    'head and shoulders': 0.87, 'double top': 0.83, 'double bottom': 0.83,
    'cup and handle': 0.80, 'ascending triangle': 0.77, 'descending triangle': 0.77,
    'golden cross': 0.85, 'death cross': 0.85, 'three white soldiers': 0.79,
    'three black crows': 0.79, 'morning star': 0.75, 'evening star': 0.75,
    'hammer': 0.70, 'shooting star': 0.70, 'engulfing': 0.72,
    'macd': 0.65, 'rsi': 0.62, 'bullish divergence': 0.75,
    'bearish divergence': 0.75, 'support': 0.58, 'resistance': 0.58,
    'breakout': 0.72, 'breakdown': 0.72,
}


# ════════════════════════════════════════════════════════════════════════
#  1. TEXT EXTRACTION
# ════════════════════════════════════════════════════════════════════════

def extract_text_from_pdf(pdf_path: str) -> Tuple[str, int]:
    """Returns (full_text, page_count)"""
    text = ""
    page_count = 0
    path = Path(pdf_path)

    # Try pdfplumber (best for tables + text)
    try:
        import pdfplumber
        with pdfplumber.open(str(path)) as pdf:
            page_count = len(pdf.pages)
            for page in pdf.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"
            logger.info(f"pdfplumber: {len(text)} chars, {page_count} pages")
            return text, page_count
    except ImportError:
        pass
    except Exception as e:
        logger.warning(f"pdfplumber fail: {e}")

    # Fallback: PyPDF2
    try:
        import PyPDF2
        with open(str(path), 'rb') as f:
            reader = PyPDF2.PdfReader(f)
            page_count = len(reader.pages)
            for page in reader.pages:
                t = page.extract_text()
                if t:
                    text += t + "\n"
        logger.info(f"PyPDF2: {len(text)} chars")
    except Exception as e:
        logger.error(f"PyPDF2 fail: {e}")

    return text, page_count


# ════════════════════════════════════════════════════════════════════════
#  2. IMAGE / GRAPH EXTRACTION FROM PDF
# ════════════════════════════════════════════════════════════════════════

def extract_images_from_pdf(pdf_path: str) -> List[Dict]:
    """
    Extract embedded images/charts from PDF pages
    Returns list of {image_array, page_num, description}
    """
    results = []
    path = Path(pdf_path)

    try:
        import pdfplumber
        import cv2

        with pdfplumber.open(str(path)) as pdf:
            for page_num, page in enumerate(pdf.pages):
                # Convert page to image for visual analysis
                page_img = page.to_image(resolution=150)
                # pdfplumber returns a PIL image
                img_pil = page_img.original
                img_array = np.array(img_pil)

                if img_array.ndim == 3:
                    img_bgr = cv2.cvtColor(img_array, cv2.COLOR_RGB2BGR)
                    
                    # Analyze if it looks like a chart/graph
                    chart_score = _score_chart_likelihood(img_bgr)
                    
                    if chart_score > 0.3:
                        visual_desc = analyze_chart_image(img_bgr)
                        results.append({
                            'page': page_num + 1,
                            'image': img_bgr,
                            'chart_score': chart_score,
                            'description': visual_desc,
                        })
                        logger.info(f"Found chart on page {page_num+1}, score={chart_score:.2f}")

    except ImportError:
        logger.warning("pdfplumber/cv2 not available for image extraction")
    except Exception as e:
        logger.error(f"Image extraction error: {e}")

    return results


def _score_chart_likelihood(img_bgr: np.ndarray) -> float:
    """Score 0-1: how likely this image is a trading chart"""
    try:
        import cv2
        
        score = 0.0
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        h, w = gray.shape

        # 1. Check for green/red candle colors (candlestick charts)
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        green_mask = cv2.inRange(hsv, np.array([40, 50, 50]), np.array([80, 255, 255]))
        red_mask = cv2.inRange(hsv, np.array([0, 50, 50]), np.array([10, 255, 255]))
        red_mask2 = cv2.inRange(hsv, np.array([160, 50, 50]), np.array([180, 255, 255]))
        red_mask = red_mask | red_mask2

        total_px = h * w
        green_ratio = np.sum(green_mask > 0) / total_px
        red_ratio = np.sum(red_mask > 0) / total_px

        if green_ratio + red_ratio > 0.02:
            score += 0.4

        # 2. Check for horizontal/vertical lines (grid lines in charts)
        edges = cv2.Canny(gray, 50, 150)
        lines = cv2.HoughLinesP(edges, 1, np.pi/180, 80, minLineLength=50, maxLineGap=10)
        if lines is not None and len(lines) > 10:
            score += 0.3

        # 3. Check aspect ratio (charts are usually wider than tall)
        if w > h * 1.2:
            score += 0.2

        # 4. Check for dark background (common in crypto charts)
        mean_brightness = np.mean(gray)
        if mean_brightness < 80:
            score += 0.1

        return min(1.0, score)

    except Exception:
        return 0.0


def analyze_chart_image(img_bgr: np.ndarray) -> str:
    """
    Analyze a chart image for visual patterns:
    - Trend direction (rising/falling)
    - Candle color dominance
    - Key pattern shapes
    Returns descriptive string
    """
    try:
        import cv2

        h, w = img_bgr.shape[:2]
        desc_parts = []

        # ── Color analysis ──
        hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
        green_mask = cv2.inRange(hsv, np.array([40, 50, 50]), np.array([80, 255, 255]))
        red_mask1 = cv2.inRange(hsv, np.array([0, 50, 50]), np.array([10, 255, 255]))
        red_mask2 = cv2.inRange(hsv, np.array([160, 50, 50]), np.array([180, 255, 255]))
        red_mask = red_mask1 | red_mask2

        green_px = np.sum(green_mask > 0)
        red_px = np.sum(red_mask > 0)
        total = max(green_px + red_px, 1)
        green_ratio = green_px / total
        red_ratio = red_px / total

        if green_ratio > 0.6:
            desc_parts.append("bullish chart: green candles dominant (bullish engulfing pattern likely)")
        elif red_ratio > 0.6:
            desc_parts.append("bearish chart: red candles dominant (bearish engulfing pattern likely)")
        else:
            desc_parts.append(f"mixed chart: {green_ratio:.0%} green, {red_ratio:.0%} red candles")

        # ── Trend direction via brightness gradient ──
        gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)
        left_half = gray[:, :w//2]
        right_half = gray[:, w//2:]

        # In a chart, brighter = higher price usually visible via candle position
        # Use edge detection to find price levels
        left_edges = cv2.Canny(left_half, 30, 100)
        right_edges = cv2.Canny(right_half, 30, 100)

        # Find highest edge position (highest price visible)
        left_rows = np.where(left_edges > 0)[0]
        right_rows = np.where(right_edges > 0)[0]

        if len(left_rows) > 5 and len(right_rows) > 5:
            left_mean = np.mean(left_rows)
            right_mean = np.mean(right_rows)
            # In image coords: lower row = higher on screen = usually higher price
            if right_mean < left_mean - h * 0.05:
                desc_parts.append("uptrend: price rising from left to right, higher highs visible")
            elif right_mean > left_mean + h * 0.05:
                desc_parts.append("downtrend: price falling from left to right, lower lows visible")
            else:
                desc_parts.append("sideways consolidation: horizontal price movement")

        # ── Shape detection for common patterns ──
        contours, _ = cv2.findContours(
            cv2.Canny(gray, 30, 100), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        tall_narrow = 0  # Long wicks = hammer/shooting star
        for cnt in contours:
            x, y, cw, ch = cv2.boundingRect(cnt)
            if ch > cw * 3 and ch > 20:  # Tall narrow shape = candle wick
                tall_narrow += 1

        if tall_narrow > 5:
            desc_parts.append("multiple long wicks detected: possible hammer or shooting star patterns")

        return "; ".join(desc_parts) if desc_parts else "chart image detected"

    except Exception as e:
        logger.error(f"Chart analysis error: {e}")
        return "chart image detected"


# ════════════════════════════════════════════════════════════════════════
#  3. TABLE EXTRACTION
# ════════════════════════════════════════════════════════════════════════

def extract_tables_from_pdf(pdf_path: str) -> List[Dict]:
    """Extract tables containing numerical data (price levels, stats)"""
    tables_data = []
    try:
        import pdfplumber
        with pdfplumber.open(pdf_path) as pdf:
            for page_num, page in enumerate(pdf.pages):
                tables = page.extract_tables()
                for tbl in tables:
                    if tbl and len(tbl) > 1:
                        # Extract numerical values
                        numbers = []
                        for row in tbl:
                            for cell in (row or []):
                                if cell:
                                    nums = re.findall(r'[\d.]+', str(cell))
                                    numbers.extend([float(n) for n in nums if n])
                        
                        if numbers:
                            tables_data.append({
                                'page': page_num + 1,
                                'raw': tbl,
                                'numbers': numbers[:50],
                                'description': f"Table with {len(numbers)} numerical values on page {page_num+1}"
                            })
    except Exception as e:
        logger.warning(f"Table extraction: {e}")
    
    return tables_data


# ════════════════════════════════════════════════════════════════════════
#  4. TEXT → PATTERN CLASSIFICATION
# ════════════════════════════════════════════════════════════════════════

def classify_text(text: str) -> Optional[Dict]:
    """Classify a text chunk as bullish/bearish/neutral with confidence"""
    lower = text.lower()

    bull_hits = [kw for kw in BULLISH_KW if kw in lower]
    bear_hits = [kw for kw in BEARISH_KW if kw in lower]
    neut_hits = [kw for kw in NEUTRAL_KW if kw in lower]

    # Pattern-specific confidence boost
    base_conf = 0.35
    for pattern, conf in PATTERN_CONFIDENCE.items():
        if pattern in lower:
            base_conf = max(base_conf, conf)

    base_conf = min(0.92, base_conf + len(bull_hits + bear_hits) * 0.05)

    bull_score = len(bull_hits) + base_conf * 0.5
    bear_score = len(bear_hits) + base_conf * 0.5
    neut_score = len(neut_hits)

    if bull_hits and bull_score > bear_score:
        return {'type': 'bullish', 'keywords': bull_hits, 'confidence': base_conf}
    elif bear_hits and bear_score > bull_score:
        return {'type': 'bearish', 'keywords': bear_hits, 'confidence': base_conf}
    elif neut_hits:
        return {'type': 'neutral', 'keywords': neut_hits, 'confidence': base_conf * 0.6}
    return None


# ════════════════════════════════════════════════════════════════════════
#  5. MAIN PARSE FUNCTION
# ════════════════════════════════════════════════════════════════════════

def parse_pdf_full(pdf_path: str) -> Dict:
    """
    Full PDF analysis pipeline:
      - Extract text → text patterns
      - Extract images → visual chart patterns
      - Extract tables → numerical patterns
    Returns: {patterns: [...], visual_patterns: [...], stats: {...}}
    """
    logger.info(f"Full PDF parse: {pdf_path}")
    result = {'patterns': [], 'visual_patterns': [], 'stats': {}}

    # ─ Text patterns ─
    text, page_count = extract_text_from_pdf(pdf_path)
    result['stats']['pages'] = page_count
    result['stats']['text_chars'] = len(text)

    if text:
        sentences = re.split(r'[.!?\n]{1,3}', text)
        seen = set()
        for sent in sentences:
            sent = sent.strip()
            if len(sent) < 25 or sent in seen:
                continue
            seen.add(sent)
            cls = classify_text(sent)
            if cls:
                pattern_name = (cls['keywords'][0] if cls['keywords'] else 'pattern').title()
                result['patterns'].append({
                    'type': cls['type'],
                    'name': pattern_name,
                    'description': sent[:500],
                    'confidence': cls['confidence'],
                    'keywords': cls['keywords'],
                    'is_visual': False,
                })

    result['stats']['text_patterns'] = len(result['patterns'])

    # ─ Visual/image patterns ─
    images = extract_images_from_pdf(pdf_path)
    for img_info in images:
        desc = img_info.get('description', '')
        if not desc:
            continue
        cls = classify_text(desc)
        ptype = cls['type'] if cls else 'neutral'
        conf = cls['confidence'] if cls else 0.55

        result['visual_patterns'].append({
            'type': ptype,
            'name': f"Visual Chart (Page {img_info['page']})",
            'description': desc,
            'confidence': conf + 0.1,  # Visual patterns get slight boost
            'keywords': cls['keywords'] if cls else [],
            'is_visual': True,
            'page': img_info['page'],
        })

    result['stats']['visual_patterns'] = len(result['visual_patterns'])
    result['stats']['total_patterns'] = len(result['patterns']) + len(result['visual_patterns'])

    logger.info(f"PDF parse complete: {result['stats']}")
    return result


def save_to_db(pdf_doc, parse_result: Dict) -> int:
    """Save all extracted patterns to database"""
    from apps.core.models import ExtractedPattern
    saved = 0

    all_patterns = parse_result['patterns'] + parse_result['visual_patterns']
    for p in all_patterns:
        try:
            ExtractedPattern.objects.create(
                document=pdf_doc,
                pattern_type=p['type'],
                name=p['name'],
                description=p['description'],
                confidence_weight=min(0.95, p['confidence']),
                keywords=p.get('keywords', []),
                is_visual_pattern=p.get('is_visual', False),
                visual_description=p.get('description', '') if p.get('is_visual') else '',
            )
            saved += 1
        except Exception as e:
            logger.error(f"Save pattern error: {e}")

    pdf_doc.pattern_count = saved
    pdf_doc.image_count = parse_result['stats'].get('visual_patterns', 0)
    pdf_doc.processed = True
    pdf_doc.save()
    return saved


def get_patterns_for_analysis() -> Dict:
    """Get all patterns grouped by type for AI analysis"""
    from apps.core.models import ExtractedPattern
    patterns = ExtractedPattern.objects.all().order_by('-confidence_weight')
    return {
        'bullish': list(patterns.filter(pattern_type='bullish').values(
            'name', 'description', 'confidence_weight', 'keywords', 'is_visual_pattern'
        )[:30]),
        'bearish': list(patterns.filter(pattern_type='bearish').values(
            'name', 'description', 'confidence_weight', 'keywords', 'is_visual_pattern'
        )[:30]),
        'neutral': list(patterns.filter(pattern_type='neutral').values(
            'name', 'description', 'confidence_weight', 'keywords', 'is_visual_pattern'
        )[:15]),
        'total': patterns.count(),
    }
