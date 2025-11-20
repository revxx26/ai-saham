import streamlit as st
import json
import pandas as pd
from god_mode_ai_final import GodModeAI

# --- KONFIGURASI HALAMAN ---
st.set_page_config(
    page_title="Gemini Trader AI v2",
    page_icon="🚀",
    layout="wide"
)

# --- FUNGSI SCANNER ---
@st.cache_data(show_spinner=False)
def run_market_scan(tickers):
    bot = GodModeAI(tickers)
    json_result = bot.run()
    return json.loads(json_result)

# --- SIDEBAR ---
with st.sidebar:
    st.header("⚙️ Control Panel")
    
    # Tombol ini penting buat reset data
    if st.button("🔄 Refresh Data Market", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()
    
    st.divider()
    
    default_tickers = ['BBCA.JK', 'BBRI.JK', 'BMRI.JK', 'BBNI.JK', 'TLKM.JK', 'ASII.JK', 'UNVR.JK', 'GOTO.JK', 'ADRO.JK', 'ANTM.JK']
    selected_tickers = st.multiselect(
        "Pilih Saham:", 
        options=['BBCA.JK', 'BBRI.JK', 'BMRI.JK', 'BBNI.JK', 'TLKM.JK', 'ASII.JK', 'UNVR.JK', 'GOTO.JK', 'ADRO.JK', 'ANTM.JK', 'ISAT.JK', 'PTBA.JK'],
        default=default_tickers
    )
    st.caption("Tips: Klik Refresh jika data fundamental kosong.")

# --- MAIN PAGE ---
st.title("🤖 Gemini Trader AI (Pro)")
st.markdown("### *Live Stock Analysis Dashboard*")
st.divider()

with st.spinner('Sedang menganalisa pasar...'):
    try:
        data = run_market_scan(selected_tickers)
        
        if not data:
            st.error("Gagal mengambil data. Silakan refresh.")
        else:
            # Layout Grid
            cols = st.columns(3)
            
            for i, stock in enumerate(data):
                with cols[i % 3]:
                    # Tentukan Warna Kartu
                    signal_text = stock['signal'].split(' ')[0] # Ambil kata pertama (STRONG/BUY/SELL)
                    card_color = "gray"
                    
                    if "STRONG" in stock['signal']: card_color = "green"
                    elif "BUY" in stock['signal']: card_color = "blue"
                    elif "SELL" in stock['signal']: card_color = "red"

                    with st.container(border=True):
                        # Header Saham
                        c1, c2 = st.columns([3, 2])
                        c1.subheader(f"{stock['ticker']}")
                        c2.markdown(f":{card_color}[**{stock['signal']}**]")
                        
                        # --- BAGIAN VALUASI (YANG KITA PERBAIKI) ---
                        fund_raw = stock.get('fundamental', '-') # Ambil data raw
                        fund_label = "N/A" # Default
                        delta_color = "off"

                        if "Under" in fund_raw:
                            fund_label = "MURAH"
                            delta_color = "normal" # Hijau
                        elif "Over" in fund_raw:
                            fund_label = "MAHAL"
                            delta_color = "inverse" # Merah
                        elif "Fair" in fund_raw:
                            fund_label = "WAJAR"
                            delta_color = "off" # Abu-abu
                        elif "N/A" in fund_raw or "-" in fund_raw:
                            fund_label = "NO DATA"
                            delta_color = "off"

                        # Tampilkan Metrics
                        m1, m2, m3 = st.columns(3)
                        m1.metric("Score", stock['score'])
                        m2.metric("AI Conf", stock['ai_confidence'])
                        m3.metric("Valuasi", fund_label, delta=None, help=f"Status Asli: {fund_raw}")

                        st.divider()
                        
                        # Action Plan
                        act = stock['action']
                        if "BELI" in act['instruction']:
                            st.markdown(f"#### 🎯 {act['instruction']}")
                            st.success(f"**Area:** {act['entry_area']}")
                            
                            # Tampilan TP/SL Sejajar
                            col_tp, col_sl = st.columns(2)
                            col_tp.metric("Target Profit", act['target_profit'])
                            col_sl.metric("Stop Loss", act['stop_loss'])
                            
                        elif "JUAL" in act['instruction']:
                            st.error(f"**🚨 {act['instruction']}**")
                            st.caption("Hindari entry sekarang.")
                        else:
                            st.warning(f"**✋ {act['instruction']}**")

                        # Analisa Detail
                        with st.expander("Analisa Detail"):
                            st.info(f"📰 **News:** {stock['top_news']}")
                            st.markdown("**Alasan AI:**")
                            for r in stock['reasons']:
                                st.caption(f"• {r}")

    except Exception as e:
        st.error(f"Error: {e}")