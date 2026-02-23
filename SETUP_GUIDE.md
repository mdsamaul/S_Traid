# 🤖 CryptoAI — Future Candle Predictor
## Complete Setup Guide (বাংলা + English)

---

## 📁 Project Structure (কী কী আছে)

```
crypto_advisor/
├── apps/
│   ├── core/                    ← Database models
│   │   └── models.py            ← PDFDocument, ExtractedPattern, CandleData, PredictionResult
│   │
│   ├── pdf_parser/
│   │   └── pdf_parser.py        ← PDF থেকে text + image + graph + table extract
│   │
│   ├── screen_capture/
│   │   └── screen_capture.py    ← Camera/screenshot থেকে chart data extract (OCR)
│   │
│   ├── ai_analyzer/
│   │   ├── ai_analyzer.py       ← Future 4 candle prediction engine
│   │   └── tasks.py             ← APScheduler — প্রতি 30s/60s auto predict
│   │
│   └── dashboard/
│       └── views.py             ← Live data API
│
├── templates/dashboard/
│   └── index.html               ← Full dashboard UI (candlestick + future candles)
│
├── Dockerfile
├── docker-compose.yml
└── requirements.txt
```

---

## ⚡ Local Setup (Step by Step)

### Step 1: Prerequisites install করো

```bash
# Python 3.11+
python --version

# Tesseract OCR (REQUIRED for chart text extraction)
# Ubuntu/Debian:
sudo apt-get install tesseract-ocr tesseract-ocr-eng

# macOS:
brew install tesseract

# Windows:
# Download: https://github.com/UB-Mannheim/tesseract/wiki
# Install করো, তারপর PATH-এ add করো
# C:\Program Files\Tesseract-OCR\tesseract.exe
```

### Step 2: Project setup

```bash
# 1. Unzip project
unzip crypto_advisor_v2.zip
cd crypto_advisor

# 2. Virtual environment
python -m venv venv
source venv/bin/activate     # Linux/Mac
# venv\Scripts\activate       # Windows

# 3. Dependencies install
pip install -r requirements.txt

# 4. Database initialize
python manage.py migrate --run-syncdb

# 5. Run!
python manage.py runserver
```

Browser: **http://localhost:8000**

---

## 🎯 কীভাবে Use করবে (How to Use)

### Step 1: PDF Upload করো
- "Upload PDF / Trading Book" section-এ click করো
- যেকোনো trading book PDF upload করো
- System automatically extract করবে:
  - 📝 Text patterns (bullish/bearish keywords)
  - 🖼️ Chart images (visual pattern analysis)
  - 📊 Tables (numerical data)
  - Pattern count দেখাবে

**Best PDFs for accuracy:**
- "Technical Analysis of Financial Markets" — John Murphy
- "Japanese Candlestick Charting" — Steve Nison
- যেকোনো BTC/ETH trading strategy PDF

### Step 2: Chart Input দাও

**Option A: Camera (সবচেয়ে ভালো):**
```
1. "Start Camera" click করো
2. Camera তোমার BTC/ETH chart screen-এর দিকে ধরো
3. "📸 Capture" click করো
4. System OCR দিয়ে price, RSI, MACD extract করবে
5. Auto-predict চলবে
```

**Option B: Screenshot Upload:**
```
1. Binance/TradingView/Bybit-এর chart screenshot নাও
2. "Upload Chart Screenshot" section-এ upload করো
3. System analyze করবে
```

**Option C: Server Screenshot (Local):**
```
1. "Server Capture" button click করো
2. Server নিজে screenshot নেবে
```

### Step 3: Prediction দেখো

Dashboard দেখাবে:
```
┌─────────────────────────────────────────┐
│  BTC: 67% UP  /  33% DOWN              │
│  ▲ BULLISH (Confidence: 34%)           │
│                                         │
│  Future Candles:                        │
│  +1: ▲ UP  72%   ≈$67,340            │
│  +2: ▲ UP  61%   ≈$67,580            │
│  +3: ▼ DOWN 54%  ≈$67,420            │
│  +4: ▲ UP  56%   ≈$67,510            │
│                                         │
│  Reasoning: RSI: rsi_oversold |         │
│  MACD: macd_positive | Candle: bullish  │
│  | PDF: Hammer, Morning Star           │
└─────────────────────────────────────────┘
```

### Step 4: Auto-Predict চালাও
- **"▶ AUTO 30s"** — প্রতি 30 সেকেন্ডে automatic prediction
- **"▶ AUTO 60s"** — প্রতি 60 সেকেন্ডে automatic prediction
- **"■ STOP"** — বন্ধ করো

---

## 🐳 Docker দিয়ে Run করো

```bash
# Build + run (সবচেয়ে সহজ)
docker-compose up --build

# OR manually:
docker build -t crypto-advisor .
docker run -p 8000:8000 -v $(pwd)/media:/app/media crypto-advisor
```

---

## ☁️ Deployment Options

### Option 1: Railway.app (Recommended — Vercel এর চেয়ে ভালো)

Railway সম্পূর্ণ Docker support করে, এবং Tesseract/OpenCV কাজ করে।

```bash
# 1. https://railway.app তে account করো
# 2. "New Project" → "Deploy from GitHub repo"
# 3. Environment variables add করো:
#    SECRET_KEY = your-secret-key-here
#    DEBUG = False
# 4. Deploy!

# OR CLI দিয়ে:
npm i -g @railway/cli
railway login
railway init
railway up
```

**Free tier:** 500 hours/month ✅

### Option 2: Render.com

```bash
# 1. https://render.com তে account করো
# 2. "New" → "Web Service" → GitHub repo connect করো
# 3. Environment: Docker
# 4. Add env vars: SECRET_KEY, DEBUG=False
# 5. Deploy!
```

### Option 3: Vercel

> ⚠️ Vercel-এ Tesseract OCR কাজ করে না (binary dependency নেই)।
> OCR ছাড়া basic prediction কাজ করবে।

```bash
# Vercel serverless এর জন্য settings.py তে যোগ করো:
# TESSDATA_PREFIX = '/tmp'  # Workaround

npm i -g vercel
vercel login
vercel --prod
```

### Option 4: DigitalOcean / AWS / VPS

```bash
# Any Linux VPS এ:
git clone your-repo
cd crypto_advisor
docker-compose up -d
# Done! Access: http://YOUR_IP:8000
```

---

## 🤖 AI Analysis Logic (কীভাবে কাজ করে)

### Signals Used:

| Signal | Bullish Weight | Bearish Weight |
|--------|---------------|----------------|
| RSI < 20 | +35% | — |
| RSI < 30 | +25% | — |
| RSI > 70 | — | -25% |
| RSI > 80 | — | -35% |
| MACD > 0 | +12% | — |
| MACD < 0 | — | -12% |
| 3 Green Candles | +20% | — |
| 3 Red Candles | — | -20% |
| PDF Bullish Pattern | +20% | — |
| PDF Bearish Pattern | — | -20% |
| Visual Bullish Color | +18% | — |
| Uptrend detected | +15% | — |

### Future Candle Logic:
```
Candle +1: Full probability (e.g., 67% UP)
Candle +2: 85% decay     (e.g., 61% UP)
Candle +3: 72% decay     (e.g., 55% UP)  
Candle +4: 61% decay     (e.g., 52% UP)

Price estimation = compound from current price + volatility model
```

---

## 🔧 Troubleshooting

| সমস্যা | সমাধান |
|--------|--------|
| Tesseract not found | `sudo apt install tesseract-ocr` |
| cv2 ImportError | `pip install opencv-python-headless` |
| Camera not working | Browser permission দাও / HTTPS লাগবে remote এ |
| No text from PDF | Image-only PDF = OCR লাগবে; pdfplumber try করো |
| Low accuracy | বেশি PDF upload করো (3-5 টা) |
| Port already in use | `python manage.py runserver 8080` |

---

## ⚠️ Disclaimer

এই tool শুধুমাত্র educational purpose এর জন্য। Cryptocurrency trading-এ real money invest করার আগে নিজে research করো। AI prediction = probability estimate, guarantee নয়।
