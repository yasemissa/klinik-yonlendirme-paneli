import json
import time
import pandas as pd
import streamlit as st
from google import genai
from google.genai import types

st.set_page_config(
    page_title="Klinik İletişim & Kriz Yönlendirme Paneli",
    page_icon="🏥",
    layout="wide",
)

# --- Kurumsal Medikal SaaS CSS ---
st.markdown(
    """
    <style>
    .hero-card {
        background: linear-gradient(135deg, #0284C7 0%, #0369A1 100%);
        color: white;
        padding: 1.5rem 2rem;
        border-radius: 14px;
        margin-bottom: 1.5rem;
        box-shadow: 0 4px 14px rgba(2, 132, 199, 0.18);
    }
    .hero-card h1 {
        margin: 0;
        font-size: 1.8rem;
        font-weight: 700;
        color: white;
    }
    .hero-card p {
        margin: 0.4rem 0 0 0;
        font-size: 0.98rem;
        opacity: 0.92;
        color: #E0F2FE;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        padding: 1rem 1.2rem;
        border-radius: 12px;
        box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
    }
    .stTabs [data-baseweb="tab-list"] {
        gap: 8px;
    }
    .stTabs [data-baseweb="tab"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-radius: 8px 8px 0 0;
        padding: 0.5rem 1.2rem;
        font-weight: 600;
    }
    .stTabs [aria-selected="true"] {
        background-color: #E0F2FE !important;
        border-color: #0284C7 !important;
        color: #0369A1 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# --- Başlık Bandı ---
st.markdown(
    """
    <div class="hero-card">
        <h1>🏥 Klinik İletişim &amp; Kriz Yönlendirme Paneli</h1>
        <p>Hasta mesajlarını anlık analiz eder, aciliyet skoru üretir, doğru birime yönlendirir ve kurumsal yanıt taslağı hazırlar.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

BIRIMLER = [
    "Acil / Tıbbi Kriz",
    "Randevu / Değişiklik",
    "Laboratuvar / Sonuç",
    "Muhasebe / Fatura",
    "Şikayet / İletişim",
]

# --- Türkçe Karakter Normalizasyonu (i/ı/ş/ğ/ü/ö/ç) ---
def normalize_tr(metin: str) -> str:
    ceviri = str.maketrans("İIıŞşĞğÜüÖöÇç", "iiissgguuoocc")
    return str(metin).strip().translate(ceviri).lower()

BIRIM_ESLEME = {normalize_tr(b): b for b in BIRIMLER}

def birim_duzelt(ham_birim: str) -> str:
    norm = normalize_tr(ham_birim)
    if norm in BIRIM_ESLEME:
        return BIRIM_ESLEME[norm]
    for anahtar, gercek in BIRIM_ESLEME.items():
        if anahtar.split("/")[0].strip() in norm:
            return gercek
    return str(ham_birim).strip()

# --- Gizli Anahtar (Streamlit Secrets) Kontrolü ---
def get_secret_api_key() -> str:
    try:
        return st.secrets.get("GEMINI_API_KEY", "")
    except Exception:
        return ""

secret_key = get_secret_api_key()

# --- Yan Menü: API Anahtarı & Hızlı Örnekler ---
with st.sidebar:
    st.header("⚙️ Sistem Ayarları")
    if secret_key:
        st.success("🔒 Demo Modu Aktif (Gizli API anahtarı tanımlı)")
        girilen_key = st.text_input(
            "İstersen kendi Gemini API Key'ini gir (opsiyonel):",
            type="password",
            help="Boş bırakırsan güvenli Demo anahtarı kullanılır.",
        )
        api_key = girilen_key.strip() if girilen_key.strip() else secret_key
    else:
        api_key = st.text_input(
            "Gemini API Key",
            type="password",
            help="Google AI Studio'dan aldığın anahtarı buraya yapıştır.",
        )
    st.divider()
    st.subheader("Hızlı Test Örnekleri")
    st.caption("Kutuya yazmakla uğraşmadan tek tıkla doldur:")
    if st.button("🚨 Acil Alerji Vakası", use_container_width=True):
        st.session_state["ornek_mesaj"] = "Dün doktorun verdiği antibiyotiği içtim, bugün yüzümde kabarıklık ve nefes darlığı başladı. Ne yapmalıyım?"
    if st.button("📅 Randevu Erteleme", use_container_width=True):
        st.session_state["ornek_mesaj"] = "Yarın saat 14:00'teki randevumu haftaya salı gününe alabilir miyiz?"
    if st.button("🧪 MR / Tahlil Sonucu", use_container_width=True):
        st.session_state["ornek_mesaj"] = "Geçen hafta çekilen beyin MR'ımın CD'sini ve raporunu nasıl alabilirim?"
    if st.button("💳 Çift Çekim / Fatura", use_container_width=True):
        st.session_state["ornek_mesaj"] = "Kredi kartımdan işlem iki kez çekilmiş, fazla alınan tutarı geri alabilir miyim?"
    st.divider()
    st.info("Bu panel, skorlama tabanlı geliştirilmiş kelime kuralları ile Gemini API performansını karşılaştırır.")

# --- Puanlamalı & Geliştirilmiş Kelime Kuralı (Baseline v2) ---
KURAL_SOZLUGU = {
    "Acil / Tıbbi Kriz": [
        "kanama", "nefes", "gogus", "bayil", "alerji", "sis", "acil", "ates", "kus",
        "bilinc", "morar", "tansiyon", "carpinti", "yutkun", "kaza", "kirik", "dustu",
        "ari sok", "zehir", "sayikla", "dikis", "akinti", "sol kol", "sikisma", "ter bas",
        "kipirdat", "nefes dar", "kabarik", "intihar", "bilinci", "kan kus", "nbz", "nobet",
        "bas don", "siddetli agri", "nefes al", "bogul", "yanik", "carpma"
    ],
    "Randevu / Değişiklik": [
        "randevu", "iptal", "ertele", "saat", "muayene", "musait", "sira", "check-up",
        "kontrol", "erken", "gun al", "haftaya", "yarin", "gecik", "seans", "online",
        "goruntulu", "hekim", "yer ayirt", "bosluk", "degistir", "gün", "tarih", "kac",
        "acik mi", "calisma saat", "doktor", "poliklinik", "slot", "kaydir"
    ],
    "Laboratuvar / Sonuç": [
        "sonuc", "tahlil", "kan", "emar", "mr", "rapor", "e-nabiz", "enabiz", "patoloji",
        "idrar", "ultrason", "rontgen", "vitamin", "b12", "tiroid", "pcr", "biyopsi",
        "gaita", "ekg", "gebelik", "tarama", "tetkik", "cd", "goruntu", "film", "lab",
        "laboratuvar", "kagit", "cikti", "barkod", "degerler", "hormon", "demiri"
    ],
    "Muhasebe / Fatura": [
        "fatura", "ucret", "fiyat", "odeme", "sigorta", "iade", "kart", "taksit", "indirim",
        "makbuz", "vergi", "iban", "havale", "sgk", "provizyon", "kurumsal", "katilim payi",
        "paket", "para", "tarife", "cift cek", "dekont", "pos", "kredi kart", "hesap",
        "bakiye", "tutar", "masraf", "anlasmali", "tamamlayici", "fark ucreti"
    ],
    "Şikayet / İletişim": [
        "sikayet", "kaba", "ilgisiz", "temiz", "hijyen", "bekle", "konum", "adres",
        "otopark", "ulasim", "telefon", "acmiyor", "ulasil", "memnun degil", "saygi",
        "temizlik", "bashekim", "resmi", "hak", "haksiz", "oda sicak", "battaniye",
        "guler yuz", "tesekkur", "memnun", "iletisim", "ulas", "sekreter", "personel"
    ],
}

def kelime_kurali_tahmin(metin: str) -> str:
    m = normalize_tr(metin)
    puanlar = {birim: 0 for birim in BIRIMLER}
    for birim, kelimeler in KURAL_SOZLUGU.items():
        for k in kelimeler:
            if k in m:
                # Daha spesifik/uzun kalıplara biraz daha yüksek ağırlık
                puanlar[birim] += 2 if " " in k else 1

    en_yuksek_puan = max(puanlar.values())
    if en_yuksek_puan == 0:
        return "Şikayet / İletişim"

    # Eşitlik durumunda aciliyet önceliği (BIRIMLER sırasına göre ilk gelen kazanır)
    for birim in BIRIMLER:
        if puanlar[birim] == en_yuksek_puan:
            return birim
    return "Şikayet / İletişim"

# --- Gemini API ile Analiz ---
def gemini_analiz(metin: str, key: str) -> dict:
    client = genai.Client(api_key=key)
    prompt = f"""
    Sen bir özel hastane/klinik hasta iletişim asistanısın. Aşağıdaki hasta mesajını analiz et.
    Sadece geçerli bir JSON nesnesi döndür. Şema şu şekilde olmalı:
    {{
      "birim": "{', '.join(BIRIMLER)}" seçeneklerinden birebir aynı yazılımla (Türkçe karakterlere dikkat ederek) EN UYGUN olan tek biri,
      "duygu": "Olumlu", "Nötr", "Endişeli" veya "Öfkeli",
      "aciliyet_skoru": 1 ile 10 arasında bir tam sayı (10 = hayati/acil kriz, 1 = rutin bilgi),
      "kisa_gerekce": "Neden bu birimi ve skoru verdiğini anlatan 1 cümle",
      "yanit_taslagi": "Hastaya gönderilmeye hazır, kurumsal, empatik ve net Türkçe yanıt taslağı (Acil durumda mutlaka 112 / en yakın acil servis uyarısı ekle)"
    }}

    Hasta Mesajı: "{metin}"
    """
    for deneme in range(5):
        try:
            response = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json"),
            )
            veri = json.loads(response.text)
            veri["birim"] = birim_duzelt(veri.get("birim", ""))
            return veri
        except Exception as e:
            if deneme == 4:
                raise e
            hata_metni = str(e)
            if "429" in hata_metni or "RESOURCE_EXHAUSTED" in hata_metni:
                time.sleep(20)
            else:
                time.sleep(3)

# --- Sekmeler ---
tab1, tab2 = st.tabs(["🔎 Canlı Mesaj Analizi", "📊 Kıyaslama Raporu (Test Seti)"])

with tab1:
    varsayilan_mesaj = st.session_state.get(
        "ornek_mesaj",
        "Dün doktorun verdiği antibiyotiği içtim, bugün yüzümde kabarıklık ve nefes darlığı başladı. Ne yapmalıyım?",
    )
    ornek_mesaj = st.text_area("Hasta mesajını buraya yaz veya soldaki örneklerden birini seç:", value=varsayilan_mesaj, height=110)

    if st.button("Mesajı Analiz Et", type="primary"):
        if not api_key:
            st.warning("Lütfen sol menüden Gemini API Key gir.")
        elif not ornek_mesaj.strip():
            st.warning("Lütfen bir mesaj yaz.")
        else:
            with st.spinner("Klinik analiz yapılıyor..."):
                sonuc = gemini_analiz(ornek_mesaj, api_key)
                kural_tahmini = kelime_kurali_tahmin(ornek_mesaj)

            c1, c2, c3 = st.columns(3)
            c1.metric("Yönlendirilen Birim", sonuc["birim"])
            c2.metric("Duygu Durumu", sonuc["duygu"])
            c3.metric("Aciliyet / Kriz Skoru", f"{sonuc['aciliyet_skoru']} / 10")

            if sonuc["aciliyet_skoru"] >= 8:
                st.error(f"KRİTİK UYARI: Yüksek aciliyet tespit edildi. Gerekçe: {sonuc['kisa_gerekce']}")
            elif sonuc["aciliyet_skoru"] >= 5:
                st.warning(f"Orta-Yüksek Öncelik. Gerekçe: {sonuc['kisa_gerekce']}")
            else:
                st.success(f"Normal Öncelik. Gerekçe: {sonuc['kisa_gerekce']}")

            st.subheader("Otomatik Yanıt Taslağı (Onay Öncesi)")
            st.text_area("Düzenleyip hastaya gönderebilirsin:", value=sonuc["yanit_taslagi"], height=130)
            st.caption(f"Karşılaştırma — Puanlamalı kelime kuralı tahmini: **{kural_tahmini}**")

with tab2:
    st.subheader("Puanlamalı Kelime Kuralı vs. Gemini API")
    st.write("Test CSV dosyanı (`mesaj`, `gercek_birim`) yükleyerek genel ve kategori bazlı doğruluk analizini çıkarabilirsin.")
    yuklenen = st.file_uploader("Test CSV dosyası yükle", type=["csv"])
    if yuklenen and st.button("Testi Çalıştır", type="primary"):
        if not api_key:
            st.warning("Lütfen sol menüden Gemini API Key gir.")
        else:
            df = pd.read_csv(yuklenen)
            kural_dogru, gemini_dogru = 0, 0
            ilerleme = st.progress(0)
            durum = st.empty()
            sonuclar = []
            toplam = len(df)
            for i, row in df.iterrows():
                durum.info(f"Analiz ediliyor: {i + 1} / {toplam} (Ücretsiz API hız sınırı nedeniyle her mesaj arası kısa bekleme yapılıyor...)")
                k_tahmin = kelime_kurali_tahmin(str(row["mesaj"]))
                g_sonuc = gemini_analiz(str(row["mesaj"]), api_key)
                g_tahmin = birim_duzelt(g_sonuc["birim"])
                gercek = birim_duzelt(str(row["gercek_birim"]).strip())
                kural_dogru += int(k_tahmin == gercek)
                gemini_dogru += int(g_tahmin == gercek)
                sonuclar.append({
                    "Mesaj": row["mesaj"],
                    "Gerçek Birim": gercek,
                    "Kelime Kuralı": k_tahmin,
                    "Gemini": g_tahmin,
                    "Aciliyet": g_sonuc["aciliyet_skoru"]
                })
                ilerleme.progress((i + 1) / toplam)
                if i + 1 < toplam:
                    time.sleep(4.5)

            durum.success("Test tamamlandı!")
            k_oran = round(100 * kural_dogru / toplam, 1)
            g_oran = round(100 * gemini_dogru / toplam, 1)

            m1, m2 = st.columns(2)
            m1.metric("Puanlamalı Kelime Kuralı", f"%{k_oran}", f"{kural_dogru}/{toplam}")
            m2.metric("Gemini API Doğruluğu", f"%{g_oran}", f"{gemini_dogru}/{toplam}")

            grafik_df = pd.DataFrame({
                "Yöntem": ["Kelime Kuralı", "Gemini API"],
                "Doğruluk (%)": [k_oran, g_oran]
            }).set_index("Yöntem")
            st.bar_chart(grafik_df, color="#0284C7")

            sonuc_df = pd.DataFrame(sonuclar)

            # --- Kategori Bazlı Doğruluk Tablosu ---
            st.divider()
            st.subheader("📌 Kategori Bazlı Doğruluk Analizi")
            kategori_satirlari = []
            for birim in BIRIMLER:
                alt = sonuc_df[sonuc_df["Gerçek Birim"] == birim]
                if len(alt) == 0:
                    continue
                k_d = (alt["Kelime Kuralı"] == birim).sum()
                g_d = (alt["Gemini"] == birim).sum()
                kategori_satirlari.append({
                    "Birim": birim,
                    "Toplam Mesaj": len(alt),
                    "Kelime Kuralı Doğru": f"{k_d}/{len(alt)}",
                    "Kelime Kuralı (%)": round(100 * k_d / len(alt), 1),
                    "Gemini Doğru": f"{g_d}/{len(alt)}",
                    "Gemini (%)": round(100 * g_d / len(alt), 1),
                })
            st.dataframe(pd.DataFrame(kategori_satirlari), use_container_width=True, hide_index=True)

            # --- Karmaşıklık Matrisi (Hata Dağılımı) ---
            st.subheader("🔀 Hata Dağılımı (Karmaşıklık Matrisi)")
            matris_tab1, matris_tab2 = st.tabs(["Kelime Kuralı Matrisi", "Gemini API Matrisi"])
            with matris_tab1:
                cm_kural = pd.crosstab(sonuc_df["Gerçek Birim"], sonuc_df["Kelime Kuralı"], rownames=["Gerçek"], colnames=["Tahmin"])
                st.dataframe(cm_kural, use_container_width=True)
            with matris_tab2:
                cm_gemini = pd.crosstab(sonuc_df["Gerçek Birim"], sonuc_df["Gemini"], rownames=["Gerçek"], colnames=["Tahmin"])
                st.dataframe(cm_gemini, use_container_width=True)

            # --- Sadece Hatalı Tahminler ---
            hatali_kural = sonuc_df[sonuc_df["Gerçek Birim"] != sonuc_df["Kelime Kuralı"]]
            if not hatali_kural.empty:
                with st.expander(f"Kelime Kuralının Kaçırdığı Mesajları Gör ({len(hatali_kural)} adet)"):
                    st.dataframe(hatali_kural[["Mesaj", "Gerçek Birim", "Kelime Kuralı", "Gemini"]], use_container_width=True, hide_index=True)

            st.divider()
            st.subheader("Tüm Sonuç Tablosu")
            st.dataframe(sonuc_df, use_container_width=True, hide_index=True)

            csv_indir = sonuc_df.to_csv(index=False).encode("utf-8-sig")
            st.download_button(
                label="📥 Raporu CSV Olarak İndir",
                data=csv_indir,
                file_name="klinik_kiyaslama_raporu.csv",
                mime="text/csv",
            )