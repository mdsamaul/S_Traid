"""
screen_capture.py
=================
Real-time screen/camera capture and chart data extraction:
  - Live camera frame capture (webcam pointed at trading screen)
  - Screenshot of trading app
  - OCR: extract price, OHLC, RSI, MACD, volume, timeframe
  - Color analysis: candle direction detection
  - Build CandleData objects from extracted info
"""
import re
import logging
import numpy as np
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


# ════════════════════════════════════════════════════════════════════════
#  CAMERA / SCREEN CAPTURE
# ════════════════════════════════════════════════════════════════════════

def capture_from_webcam(camera_index: int = 0) -> Optional[np.ndarray]:
    """Capture a single frame from webcam (pointed at trading screen)"""
    try:
        import cv2
        cap = cv2.VideoCapture(camera_index)
        if not cap.isOpened():
            logger.warning(f"Cannot open camera {camera_index}")
            return None
        ret, frame = cap.read()
        cap.release()
        return frame if ret else None
    except ImportError:
        logger.error("cv2 not installed")
        return None
    except Exception as e:
        logger.error(f"Webcam capture error: {e}")
        return None


def capture_screenshot(x=0, y=0, width=None, height=None) -> Optional[np.ndarray]:
    """Take a screenshot of the trading app window"""
    try:
        import pyautogui
        import cv2
        ss = pyautogui.screenshot(region=(x, y, width, height) if width else None)
        arr = np.array(ss)
        return cv2.cvtColor(arr, cv2.COLOR_RGB2BGR)
    except ImportError:
        logger.error("pyautogui not installed")
        return None
    except Exception as e:
        logger.error(f"Screenshot error: {e}")
        return None


def load_image_file(path: str) -> Optional[np.ndarray]:
    """Load an uploaded image file"""
    try:
        import cv2
        img = cv2.imread(path)
        return img
    except Exception as e:
        logger.error(f"Image load error: {e}")
        return None


def save_frame(frame: np.ndarray, save_dir: str) -> str:
    """Save frame to disk, return relative path"""
    import cv2
    Path(save_dir).mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    filepath = str(Path(save_dir) / f"frame_{ts}.png")
    cv2.imwrite(filepath, frame)
    return filepath


# ════════════════════════════════════════════════════════════════════════
#  IMAGE PREPROCESSING FOR OCR
# ════════════════════════════════════════════════════════════════════════

def preprocess_for_ocr(frame: np.ndarray) -> np.ndarray:
    """Enhance image for better Tesseract OCR accuracy"""
    try:
        import cv2
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray, h=10)
        # Sharpen
        kernel = np.array([[0, -1, 0], [-1, 5, -1], [0, -1, 0]])
        sharp = cv2.filter2D(denoised, -1, kernel)
        # Adaptive threshold
        thresh = cv2.adaptiveThreshold(
            sharp, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 11, 2
        )
        # Upscale 2x for better OCR
        scaled = cv2.resize(thresh, None, fx=2.5, fy=2.5, interpolation=cv2.INTER_CUBIC)
        return scaled
    except Exception as e:
        logger.error(f"Preprocess error: {e}")
        return frame


def run_ocr(frame: np.ndarray) -> str:
    """Run Tesseract OCR on frame, return extracted text"""
    try:
        import pytesseract
        preprocessed = preprocess_for_ocr(frame)
        # PSM 6 = uniform block of text | OEM 3 = best available
        text = pytesseract.image_to_string(preprocessed, config='--psm 6 --oem 3')
        return text.strip()
    except ImportError:
        logger.error("pytesseract not installed")
        return ""
    except Exception as e:
        logger.error(f"OCR error: {e}")
        return ""


# ════════════════════════════════════════════════════════════════════════
#  CHART DATA EXTRACTION FROM OCR TEXT
# ════════════════════════════════════════════════════════════════════════

def parse_prices(text: str) -> List[float]:
    """Extract price values from OCR text"""
    prices = []
    # Match: 65,432.10 | 65432.10 | $65,432
    patterns = [
        r'\$?\s*([\d]{2,3}[,\d]*\.\d{1,6})',  # With decimals
        r'\$?\s*([\d]{4,7})',                    # Integer prices
    ]
    for pat in patterns:
        for m in re.findall(pat, text):
            try:
                v = float(m.replace(',', ''))
                if 50 <= v <= 15_000_000:
                    prices.append(v)
            except ValueError:
                pass
    return list(dict.fromkeys(prices))  # Deduplicate preserving order


def parse_ohlc(text: str) -> Dict:
    """Try to extract OHLC data from text"""
    ohlc = {}
    lower = text.lower()
    patterns = {
        'open': r'o[pen]*[\s:]+\$?([\d,]+\.?\d*)',
        'high': r'h[igh]*[\s:]+\$?([\d,]+\.?\d*)',
        'low': r'l[ow]*[\s:]+\$?([\d,]+\.?\d*)',
        'close': r'c[lose]*[\s:]+\$?([\d,]+\.?\d*)',
    }
    for key, pat in patterns.items():
        m = re.search(pat, lower)
        if m:
            try:
                ohlc[key] = float(m.group(1).replace(',', ''))
            except ValueError:
                pass
    return ohlc


def parse_indicators(text: str) -> Dict:
    """Extract RSI, MACD, Volume from OCR text"""
    result = {'rsi': None, 'macd': None, 'macd_signal': None, 'volume': None}
    lower = text.lower()

    # RSI
    m = re.search(r'rsi[\s\(]*(14)?[\s:)]*([0-9]{1,2}\.?[0-9]*)', lower)
    if m:
        try:
            v = float(m.group(2))
            if 0 <= v <= 100:
                result['rsi'] = v
        except ValueError:
            pass

    # MACD
    m = re.search(r'macd[\s:]*([+-]?[0-9]+\.?[0-9]*)', lower)
    if m:
        try:
            result['macd'] = float(m.group(1))
        except ValueError:
            pass

    # MACD Signal
    m = re.search(r'signal[\s:]*([+-]?[0-9]+\.?[0-9]*)', lower)
    if m:
        try:
            result['macd_signal'] = float(m.group(1))
        except ValueError:
            pass

    # Volume
    m = re.search(r'vol(?:ume)?[\s:]*([0-9,.]+[kmbt]?)', lower)
    if m:
        vs = m.group(1).lower().replace(',', '')
        multipliers = {'k': 1e3, 'm': 1e6, 'b': 1e9, 't': 1e12}
        try:
            for suffix, mult in multipliers.items():
                if vs.endswith(suffix):
                    result['volume'] = float(vs[:-1]) * mult
                    break
            else:
                result['volume'] = float(vs)
        except ValueError:
            pass

    return result


def parse_percentages(text: str) -> List[float]:
    """Extract percentage changes from text"""
    pcts = []
    for m in re.findall(r'([+-]?\d+\.?\d*)\s*%', text):
        try:
            v = float(m)
            if -200 <= v <= 1000:
                pcts.append(v)
        except ValueError:
            pass
    return pcts


def parse_timeframe(text: str) -> Optional[str]:
    """Detect chart timeframe"""
    lower = text.lower()
    for tf in ['1m', '3m', '5m', '15m', '30m', '1h', '2h', '4h', '6h', '12h', '1d', '1w']:
        if tf in lower or tf.replace('m', ' min') in lower or tf.replace('h', ' hour') in lower:
            return tf
    return None


def detect_coin(text: str) -> Optional[str]:
    """Detect which coin is on screen"""
    lower = text.lower()
    if 'btc' in lower or 'bitcoin' in lower or 'xbt' in lower:
        return 'BTC'
    if 'eth' in lower or 'ethereum' in lower or 'ether' in lower:
        return 'ETH'
    return None


# ════════════════════════════════════════════════════════════════════════
#  VISUAL CANDLE ANALYSIS (no OCR)
# ════════════════════════════════════════════════════════════════════════

def analyze_candle_colors(frame: np.ndarray) -> Dict:
    """
    Detect candlestick colors from chart image
    Returns: {green_ratio, red_ratio, dominant, recent_candles}
    """
    try:
        import cv2
        hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

        green_mask = cv2.inRange(hsv, np.array([40, 50, 50]), np.array([80, 255, 255]))
        red1 = cv2.inRange(hsv, np.array([0, 50, 50]), np.array([10, 255, 255]))
        red2 = cv2.inRange(hsv, np.array([160, 50, 50]), np.array([180, 255, 255]))
        red_mask = red1 | red2

        h, w = frame.shape[:2]
        total = h * w

        green_ratio = np.sum(green_mask > 0) / total
        red_ratio = np.sum(red_mask > 0) / total

        # Analyze right side of chart (most recent candles)
        right_third = frame[:, w * 2 // 3:]
        right_hsv = cv2.cvtColor(right_third, cv2.COLOR_BGR2HSV)
        rg = cv2.inRange(right_hsv, np.array([40, 50, 50]), np.array([80, 255, 255]))
        rr1 = cv2.inRange(right_hsv, np.array([0, 50, 50]), np.array([10, 255, 255]))
        rr2 = cv2.inRange(right_hsv, np.array([160, 50, 50]), np.array([180, 255, 255]))
        rr = rr1 | rr2
        rt = right_third.shape[0] * right_third.shape[1]
        recent_green = np.sum(rg > 0) / rt
        recent_red = np.sum(rr > 0) / rt

        dominant = 'bullish' if green_ratio > red_ratio else 'bearish'
        recent_dominant = 'bullish' if recent_green > recent_red else 'bearish'

        return {
            'green_ratio': round(green_ratio, 4),
            'red_ratio': round(red_ratio, 4),
            'dominant': dominant,
            'recent_dominant': recent_dominant,  # More important for prediction
            'recent_green_ratio': round(recent_green, 4),
            'recent_red_ratio': round(recent_red, 4),
        }
    except Exception as e:
        logger.error(f"Color analysis error: {e}")
        return {'dominant': 'unknown', 'recent_dominant': 'unknown'}


def detect_trend_lines(frame: np.ndarray) -> Dict:
    """Detect overall trend direction using edge/line analysis"""
    try:
        import cv2
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        edges = cv2.Canny(gray, 30, 100)
        h, w = edges.shape

        # Split into thirds
        left = edges[:, :w//3]
        mid = edges[:, w//3:2*w//3]
        right = edges[:, 2*w//3:]

        def avg_edge_height(region):
            rows = np.where(region > 0)[0]
            return np.mean(rows) if len(rows) > 10 else h // 2

        left_h = avg_edge_height(left)
        right_h = avg_edge_height(right)

        # Lower row = lower on image = lower on chart (usually)
        diff = left_h - right_h  # positive = uptrend (right side is higher on screen)

        if diff > h * 0.05:
            trend = 'uptrend'
        elif diff < -h * 0.05:
            trend = 'downtrend'
        else:
            trend = 'sideways'

        return {'trend': trend, 'trend_strength': abs(diff) / h}

    except Exception as e:
        logger.error(f"Trend detection error: {e}")
        return {'trend': 'unknown', 'trend_strength': 0}


# ════════════════════════════════════════════════════════════════════════
#  FULL FRAME ANALYSIS
# ════════════════════════════════════════════════════════════════════════

def analyze_frame(frame: np.ndarray) -> Dict:
    """
    Complete analysis of a single frame/screenshot:
    Returns all extracted chart data
    """
    result = {
        'raw_ocr_text': '',
        'coin': None,
        'current_price': None,
        'prices': [],
        'ohlc': {},
        'percentages': [],
        'indicators': {},
        'timeframe': None,
        'color_analysis': {},
        'trend': {},
    }

    if frame is None:
        return result

    # OCR
    ocr_text = run_ocr(frame)
    result['raw_ocr_text'] = ocr_text

    # Parse OCR data
    result['coin'] = detect_coin(ocr_text)
    result['prices'] = parse_prices(ocr_text)
    result['current_price'] = result['prices'][0] if result['prices'] else None
    result['ohlc'] = parse_ohlc(ocr_text)
    result['percentages'] = parse_percentages(ocr_text)
    result['indicators'] = parse_indicators(ocr_text)
    result['timeframe'] = parse_timeframe(ocr_text)

    # Visual analysis
    result['color_analysis'] = analyze_candle_colors(frame)
    result['trend'] = detect_trend_lines(frame)

    return result


def process_uploaded_image(image_path: str) -> Dict:
    """Process a user-uploaded chart image"""
    frame = load_image_file(image_path)
    if frame is None:
        return {'error': 'Cannot read image'}
    return analyze_frame(frame)
