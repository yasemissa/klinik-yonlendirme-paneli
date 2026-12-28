# Klinik İletişim & Kriz Yönlendirme Paneli

Hastane ve kliniklere gelen hasta mesajlarını analiz edip doğru birime yönlendiren, aciliyet durumunu belirleyen ve hızlı bir yanıt taslağı oluşturan bir Streamlit uygulaması.

**Canlı Demo:** [Uygulamayı Aç]([https://klinik-yonlendirme-paneli-lmxgvbyedpatpujfqqnql9x.streamlit.app](https://klinik-yonlendirme-paneli-lmgvbyedpatpujfgqnqf9x.streamlit.app))

## Neden Yaptım?
Hasta mesajlarının yanlış birime gitmesi (özellikle acil bir durumun sıradan bir şikayet ya da randevu talebi sanılması) ciddi zaman kaybına ve riske yol açabiliyor. Bu projede klasik bir kelime kuralı sistemiyle **Google Gemini API**'nin aynı mesajlar üzerindeki performansını adil bir şekilde kıyaslamak istedim.

## Test Sonuçları (80 Mesaj)
Önce basit bir kelime kuralı yazdım, sonra puanlama sistemi ve genişletilmiş sözlükle bunu **%85** doğruluğa kadar çıkardım. Ardından aynı 80 mesajlık veri setini Gemini API ile test ettim:

| Yöntem | Genel Doğruluk | Doğru / Toplam |
| :--- | :---: | :---: |
| Puanlamalı Kelime Kuralı | %85.0 | 68 / 80 |
| **Gemini API (Flash-lite)** | **%100.0** | **80 / 80** |

Sabit kelimelerin olduğu **Laboratuvar / Sonuç** mesajlarında iki yöntem de tam isabet sağladı. Asıl fark, dolaylı anlatımlı **Şikayet** (%75 vs %100) ve kritik **Acil / Tıbbi Kriz** (%68.8 vs %100) mesajlarında ortaya çıktı.

## Uygulamada Neler Var?
- **Canlı Mesaj Analizi:** Hazır senaryolarla veya kendi yazdığın bir hasta mesajıyla anlık birim yönlendirme ve aciliyet analizi.
- **Kıyaslama Raporu:** Test CSV'si üzerinde kategori bazlı doğruluk tablosu, hata dağılımı ve indirilebilir rapor.
- **Güvenli Demo Modu:** API anahtarı `st.secrets` ile gizlendiği için ziyaretçiler kendi anahtarını girmeden uygulamayı doğrudan deneyebilir.

## Kullanılan Teknolojiler
Python, Streamlit, Pandas, Google Gemini API
