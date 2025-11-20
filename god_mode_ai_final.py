import yfinance as yf
import pandas as pd
import ta
import numpy as np
import json
import feedparser
import urllib.parse
import math
from sklearn.ensemble import RandomForestClassifier

class GodModeAI:
    def __init__(self, tickers):
        self.tickers = tickers
        self.results = []
        self.positive_keywords = ["laba", "naik", "tumbuh", "dividen", "akuisisi", "kerjasama", "untung", "melonjak", "terbang", "rekor", "positif", "buyback", "proyek", "merger"]
        self.negative_keywords = ["rugi", "turun", "anjlok", "longsor", "gugat", "pailit", "utang", "korupsi", "beban", "negatif", "jual", "phk", "suspensi", "batal"]

    def layer_macro_check(self):
        try:
            ihsg = yf.Ticker("^JKSE")
            hist = ihsg.history(period="3mo")
            if len(hist) < 50: return True, "Skip", 0
            ma50 = hist['Close'].rolling(window=50).mean().iloc[-1]
            current = hist['Close'].iloc[-1]
            price_1mo_ago = hist['Close'].iloc[-22]
            ihsg_return = (current - price_1mo_ago) / price_1mo_ago
            return True, "Bullish" if current > ma50 else "Bearish", ihsg_return
        except: return True, "Skip Macro", 0

    # --- PERBAIKAN UTAMA DI SINI (LOGIKA VALUASI BERTINGKAT) ---
    def layer_valuation(self, info, current_price, df_history):
        val_msg = "Fair Value"
        val_score = 0
        
        try:
            # OPSI 1: RUMUS GRAHAM (EPS & Book Value)
            eps = info.get('trailingEps', None)
            bvps = info.get('bookValue', None)
            
            if eps and bvps:
                fair_value = math.sqrt(22.5 * eps * bvps)
                diff = (fair_value - current_price) / current_price
                if diff > 0.10: return f"Undervalued {diff*100:.0f}% (Graham)", 15
                elif diff < -0.10: return f"Overvalued {abs(diff)*100:.0f}% (Graham)", -10
                return "Fair Value (Graham)", 0

            # OPSI 2: PE RATIO (Jika Opsi 1 Gagal)
            pe = info.get('trailingPE', None)
            if pe:
                if pe < 10: return f"Murah (PE {pe:.1f}x)", 15
                elif pe > 25: return f"Mahal (PE {pe:.1f}x)", -10
                return f"Wajar (PE {pe:.1f}x)", 0

            # OPSI 3: 52-WEEK PRICE POSITION (Jika Opsi 1 & 2 Gagal)
            # Kita cek harga sekarang dibanding harga terendah setahun terakhir
            # Kalau dekat harga terendah = Murah
            year_low = df_history['Low'].min()
            year_high = df_history['High'].max()
            
            # Posisi harga (0% = di low, 100% = di high)
            position = (current_price - year_low) / (year_high - year_low)
            
            if position < 0.2: return "Diskon (Near 52W Low)", 10
            elif position > 0.8: return "Premium (Near 52W High)", -5
            
            return "Harga Wajar (Mid Range)", 0

        except:
            return "N/A", 0

    def layer_news_sentiment(self, ticker):
        clean_ticker = ticker.replace(".JK", "")
        encoded_query = urllib.parse.quote(f"saham {clean_ticker}")
        rss_url = f"https://news.google.com/rss/search?q={encoded_query}&hl=id-ID&gl=ID&ceid=ID:id"
        try:
            feed = feedparser.parse(rss_url)
            entries = feed.entries[:1]
            if not entries: return 0, "-"
            total_score = 0
            headlines = []
            for entry in entries:
                headlines.append(entry.title)
                title = entry.title.lower()
                for w in self.positive_keywords: 
                    if w in title: total_score += 10
                for w in self.negative_keywords: 
                    if w in title: total_score -= 10
            return total_score, headlines[0] if headlines else "-"
        except: return 0, "Gagal"

    def calculate_indicators(self, df):
        stoch = ta.momentum.StochasticOscillator(high=df['High'], low=df['Low'], close=df['Close'], window=14, smooth_window=3)
        df['STOCH_k'] = stoch.stoch()
        df['STOCH_d'] = stoch.stoch_signal()
        df['ATR'] = ta.volatility.AverageTrueRange(high=df['High'], low=df['Low'], close=df['Close'], window=14).average_true_range()
        return df

    def layer_ml_prediction(self, df):
        data = df.copy()
        data['Target'] = (data['Close'].shift(-1) > data['Close']).astype(int)
        data['Vol_Change'] = data['Volume'].pct_change()
        data.dropna(inplace=True)
        features = ['STOCH_k', 'STOCH_d', 'Vol_Change']
        if len(data) < 50: return 0.5 
        model = RandomForestClassifier(n_estimators=30, min_samples_split=10, random_state=42)
        model.fit(data[features].iloc[:-1], data['Target'].iloc[:-1])
        return model.predict_proba(data[features].iloc[[-1]])[0][1]

    def run(self):
        macro_ok, macro_msg, ihsg_return = self.layer_macro_check()
        
        for ticker in self.tickers:
            try:
                stock = yf.Ticker(ticker)
                df = yf.download(ticker, period="1y", progress=False, auto_adjust=True)
                
                if isinstance(df.columns, pd.MultiIndex): df.columns = df.columns.get_level_values(0)
                if len(df) < 50: continue

                df = self.calculate_indicators(df)
                
                close = df['Close'].iloc[-1]
                high = df['High'].iloc[-1]
                low = df['Low'].iloc[-1]
                vol_now = df['Volume'].iloc[-1]
                vol_avg = df['Volume'].mean()
                atr = df['ATR'].iloc[-1]
                k = df['STOCH_k'].iloc[-1]
                d = df['STOCH_d'].iloc[-1]
                
                price_1mo = df['Close'].iloc[-22] if len(df) > 22 else df['Close'].iloc[0]
                stock_return = (close - price_1mo) / price_1mo
                
                final_score = 50
                reasons = []

                # 1. Teknikal
                if k < 30 and k > d: 
                    final_score += 20
                    reasons.append("Teknikal Golden Cross")
                
                # 2. Bandar
                if vol_now > (vol_avg * 1.5): 
                    final_score += 15
                    reasons.append("Akumulasi Bandar")

                # 3. Berita
                news_score, top_news = self.layer_news_sentiment(ticker)
                if news_score > 0: 
                    final_score += 15
                    reasons.append("Berita Positif")
                elif news_score < 0:
                    final_score -= 15
                    reasons.append("Berita Negatif")

                # 4. AI ML
                ai_prob = self.layer_ml_prediction(df)
                if ai_prob > 0.55: final_score += 10
                elif ai_prob < 0.45: final_score -= 10

                # 5. Valuasi (NEW & ROBUST)
                try:
                    # Kita paksa ambil info, kalau gagal kita kirim dict kosong biar masuk ke logika fallback
                    try: info = stock.info 
                    except: info = {}
                    
                    # Kita kirim 'df' juga untuk hitung posisi harga tahunan (Opsi 3)
                    val_msg, val_score = self.layer_valuation(info, close, df)
                    
                    final_score += val_score
                    if val_score > 0: reasons.append("Valuasi Murah")
                except: val_msg = "Check Manual"

                # 6. RS
                if stock_return > ihsg_return: 
                    final_score += 10
                    reasons.append("Outperform IHSG")

                # STATUS
                status = "NEUTRAL"
                if final_score >= 80: status = "STRONG BUY 🚀"
                elif final_score >= 65: status = "BUY ✅"
                elif final_score <= 40: status = "SELL 🔻"

                # ACTION
                action_data = {}
                if "BUY" in status:
                    ideal_price = int(close) if "STRONG" in status else int((high+low+(2*close))/4)
                    buy_min = int(ideal_price * 0.9985)
                    buy_max = int(ideal_price * 1.0015)
                    action_data = {
                        "instruction": "ANTRI BELI",
                        "entry_area": f"{buy_min} - {buy_max}",
                        "target_profit": int(ideal_price + (atr * 2.0)),
                        "stop_loss": int(ideal_price - (atr * 1.2))
                    }
                elif "SELL" in status:
                    action_data = {"instruction": "JUAL SEKARANG", "entry_area": "-", "target_profit": "-", "stop_loss": "-"}
                else:
                    action_data = {"instruction": "WAIT & SEE", "entry_area": "-", "target_profit": "-", "stop_loss": "-"}

                result = {
                    "ticker": ticker.replace(".JK", ""),
                    "signal": status,
                    "score": final_score,
                    "fundamental": val_msg, # Sekarang isinya pasti ada teksnya
                    "ai_confidence": f"{ai_prob*100:.0f}%",
                    "top_news": top_news,
                    "action": action_data,
                    "reasons": reasons
                }
                self.results.append(result)

            except Exception as e:
                print(f"Error {ticker}: {e}")
                continue

        return json.dumps(self.results, indent=4)