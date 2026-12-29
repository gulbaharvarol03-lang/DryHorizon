# DryHorizon

**İstanbul barajları 2040'a kadar hangi koşullarda kritik seviyeye iner?**

**[Canlı sayfayı aç](https://gulbaharvarol03-lang.github.io/DryHorizon/)** (kurulum gerekmez)

Açık verilerle kurulan aylık bir su dengesi modeli, geriye dönük sınama ve Monte Carlo senaryoları.

*A monthly water-balance model of Istanbul's reservoirs with backtesting and Monte Carlo drought scenarios to 2040, built on open data.*

> Bu bir tahmin değil, senaryo karşılaştırma aracıdır. Su yönetimi kararlarında kullanılmamalıdır.

## Amaç

İstanbul'un suyunun büyük bölümü yağmurla dolan barajlardan ve Melen ile Yeşilçay'dan taşınan sudan gelir. Yağış yıldan yıla değişir, tüketim ise artıyor. DryHorizon şu soruları denemeye açar:

- Hiçbir şey değişmezse barajlar ne kadar risk altında?
- Yağış azalırsa ne olur?
- Tasarruf mu, yeni su kaynağı mı riski daha çok düşürür?
- Riski düşürmek için **en az ne kadar tasarruf** gerekir?

Amaç geleceği bilmek değil, kararların etkisini herkesin görebileceği biçimde karşılaştırmaktır.

## Nasıl çalışır?

Model bütün barajları tek bir büyük su deposu gibi düşünür ve her ay aynı hesabı yapar:

```mermaid
flowchart LR
    Y[Yağıştan gelen su] --> B[(Barajlardaki su)]
    M[Melen ve Yeşilçay'dan taşınan su] --> B
    K[Yeni su kaynağı, varsa] --> B
    B --> T[Şehrin tüketimi]
```

1. **Başlangıç:** Barajların 26 Aralık 2026'daki gerçek doluluğu alınır.
2. **Aylık hesap:** Eldeki suya gelen su eklenir, tüketim çıkarılır. Yağmurun hepsi baraja ulaşmaz; bir kısmını toprak tutar, bir kısmı buharlaşır. Model bunu da hesaplar.
3. **Kararların etkisi:** Seçilen tasarruf, yağış, tüketim artışı, buharlaşma ve yeni kaynak bu hesabı değiştirir.
4. **2000 farklı gelecek:** Gelecek yılların havası bilinemez. Bu yüzden 2000-2025 arasının gerçek hava yılları rastgele seçilip art arda dizilir, modelin geçmişteki hata payı da eklenir ve hesap 2000 kez yapılır.
5. **Risk:** Toplam doluluğun o yıl en az bir ay sonunda %20'nin altında kaldığı denemelerin oranıdır. "%86 risk", 2000 denemenin yaklaşık 1720'sinde bunun yaşandığı anlamına gelir.

Matematiksel ayrıntılar [Yöntem](#yöntem) bölümündedir.

## Sayfa nasıl kullanılır?

- **Baraj:** Su seviyesi, seçilen aydaki doluluğu gösterir. *Ortanca gelecek*, denemelerin yarısının altında, yarısının üstünde kaldığı seviyedir. *Kurak gelecek* kötü durumu gösterir; denemelerin yalnızca onda biri daha boştur. Noktalı çizgi, hiçbir şey değişmezse suyun nerede olacağıdır.
- **Yıl şeridi:** Oynat düğmesi 2027'den 2040'a ilerler. Renkler her yılın riskini gösterir.
- **Senaryo ve kararlar:** Hazır bir senaryo seçilir ya da kaydırıcılarla yenisi kurulur.
- **Ne kadar tasarruf yeter?:** Diğer ayarlar aynı kalırken 2040 riskini %20'ye veya altına indiren en küçük tasarrufu bulur (en çok %40'a kadar arar). Yalnızca 2040'a bakar; önceki yıllarda risk hedefi aşıyorsa bunu ayrıca yazar. Bu hedef de proje varsayımıdır.
- **CSV indir:** Seçilen senaryonun ayarlarını, aylık doluluğunu ve yıllık riskini Excel'de açılabilecek bir dosya olarak verir.
- **Ortadaki tutamak:** Barajın ve ayarların ekrandaki genişliğini değiştirir; çift tıklayınca sıfırlanır.

## Sonuç

![Senaryolara göre risk](docs/risk.png)

| Senaryo | Varsayım | 2030 riski | 2040 riski |
|---|---|---|---|
| Mevcut gidiş | Tüketim yılda %1,2 artar (2018-2026 eğilimi) | %44 | %86 |
| Kuraklaşma | + 2040'ta yağış %15 az, buharlaşma %5 fazla | %54 | %99 |
| Tasarruf | Mevcut gidiş + 2035'e kadar %20 tasarruf | %19 | %16 |
| Kuraklaşma + tasarruf | İkisi birlikte | %26 | %51 |
| Yeni kaynak | Mevcut gidiş + 2030'dan itibaren yılda 150 milyon m³ ek su | %21 | %50 |

*Risk:* toplam doluluğun o yıl en az bir ay sonunda %20'nin altında olma olasılığı. %20 eşiği, iklim ve tasarruf oranları ile yeni kaynak miktarı resmî değerler değil, proje varsayımlarıdır. Simülasyon 26 Aralık 2026'daki %73,84 doluluktan başlar. "Yeni kaynak" dışındaki senaryolar **yeni su kaynağı yapılmadığını** varsayar.

## Streamlit paneli

- **Karşılaştırma:** hazır senaryoları ve kaydırıcılarla kurduğun kendi senaryonu (en çok dört) yan yana gösterir.
- **Yeni su kaynağı:** miktarını ve başlama yılını seçersin.
- **Baraj haritası:** 26 Aralık 2026 doluluğu, gerçek göl sınırlarıyla.

## Modele ne kadar güvenilir?

![Geriye dönük sınama](docs/backtest.png)

| Sınama | Model hatası (MAE) | Mevsim ortalaması |
|---|---|---|
| Eğitim, 2014-2018 | 5,7 puan | 12,8 puan |
| 2019-2023, beş yıl kesintisiz | **13,9 puan** | 15,0 puan |
| 2019-2023, her yıl yeniden kurularak 12 ay | **10,2 puan** | 14,7 puan |
| Şubat 2024 - Kasım 2026, kesintisiz (12 gözlem) | **9,5 puan** | 17,3 puan |

- **İlk sürüm neden değişti:** Melen ve Yeşilçay aktarımını sabit sayan ilk sürüm, beş yıllık sınamada 20,6 puan hata ile başarısız oldu. Aktarım gerçekte 2019'da 312, 2023'te 749 milyon m³'tü. Ölçülen aktarım kullanılınca hata 13,9 puana indi. 2019-2023 sonucu ilk sürümde görüldüğü için bu dönem artık tam bağımsız sayılmaz; 2024-2026 ise model kurulduktan sonra bir kez sınandı.
- **Kalan zayıflık:** Model 2022-2023'te barajları 20 puandan fazla boş gösterdi. Beş yıllık ufukta mevsim ortalamasına üstünlüğü küçüktür.
- 2024-2026 için yalnızca 12 aylık gözlem var, neredeyse hepsi 2026'ya ait. Aradaki iki tekil değer: 26 Aralık 2024'te model %31,4, gözlem %31,8; 26 Aralık 2025'te model %10,4, gözlem %17,8.
- 2019-2026 kontrolünde simülasyon 1,6 kritik yıl bekledi, 2 yıl gerçekleşti. Bu kontrol bağımsız değildir.
- Sınamalarda gözlenen hava, aktarım ve tüketim kullanıldı; bunların tahmin hatası dahil değildir.
- 2040 senaryolarının parametreleri 2014-2026'nın tamamıyla kestirildi. Olasılıkları mutlak değil, **senaryolar arası fark** olarak okuyun.

## Yöntem

`hacim(t+1) = hacim(t) + akış + aktarım - tüketim`, 0 ile 868,7 milyon m³ arasında.

- **Akış:** tek kovalı toprak nemi modeli (yağış, Hargreaves buharlaşması); dört parametre.
- **Aktarım, geçmiş:** Melen ve Yeşilçay'dan alınan ölçülmüş su.
- **Aktarım, gelecek:** barajlar boşaldıkça artan, altı yılın ortalamasından kestirilen doğrusal kural. Üst sınır 2023'teki 749 milyon m³/yıl. Kuraklığın Melen'in kendi debisini düşürmesi hesaba katılmaz; bu, kuraklaşma senaryolarını iyimser yapar.
- **Belirsizlik:** 2000-2025 hava yılları, modelin aylık hataları ve aktarım kuralının sapmalarıyla 2000 simülasyon.

## Veri ve düzeltmeler

| Kaynak | İçerik |
|---|---|
| [İBB Açık Veri](https://data.ibb.gov.tr) (İBB Açık Veri Lisansı) | Günlük baraj doluluğu 2000-2024, tüketim 2011-2024, Melen ve Yeşilçay aktarımı 2014-2023 |
| [İSKİ baraj doluluk sayfası](https://iski.istanbul/baraj-doluluk/), erişim 26.12.2026 | Doluluk (Aralık 2024, Aralık 2025 - Aralık 2026), tüketim ve aktarım 2024-2026 |
| [NASA POWER](https://power.larc.nasa.gov) | Günlük yağış ve sıcaklık, 41,1 K 28,9 D noktası |

- Doluluk verisinde 2023'ün 130 satırı 0-1 yerine yüzde ölçeğinde; bunların ayın ilk 12 gününe ait olanlarında gün ile ay yer değiştirmiş. Kod ikisini de düzeltir.
- 25 Aralık 2007'deki bir günlük sahte sıçrama ayıklanır.
- Aylık değeri yayımlanmayan aktarımlar (2014 - Haziran 2021, 2024-2026) günlere eşit bölündü. 2024-2025 aylık tüketimi, yıllık toplamdan 2021-2023 mevsimselliğiyle türetildi.
- İSKİ bazı barajların kapasitesini güncellemiş (ör. Terkos 162 yerine yaklaşık 196 milyon m³). Harita güncel değerleri kullanır; toplam neredeyse aynı kaldığı (868,7 ve 867,9) için model eski kapasiteleri kullanır.
- Göl sınırları İBB Açık Veri'den alınıp sadeleştirildi (`data/external/dams.geojson`).
- İSKİ sayfasındaki değerler `data/external/iski.json` dosyasına elle aktarıldı; otomatik güncellenmez.

## Dosyalar

| Yer | Görevi |
|---|---|
| `docs/` | Web sayfası: `index.html` (sayfa), `style.css` (görünüm), `app.js` (etkileşim), `sim.js` (simülasyon), `data.js` (Python'dan üretilen veri), `favicon.svg` ve `apple-touch-icon.png` (simgeler), `preview.png` (paylaşım önizlemesi) |
| `dryhorizon/data.py` | Verileri indirir ve temizler |
| `dryhorizon/model.py`, `validate.py` | Su dengesi modeli ve geriye dönük sınama |
| `dryhorizon/scenarios.py` | 2040 senaryoları |
| `dryhorizon/plots.py`, `web.py` | README grafikleri ve web sayfasının verisi |
| `app.py` | Streamlit paneli |
| `data/` | İşlenmiş veriler, model parametreleri ve elle aktarılan İSKİ değerleri |
| `tests/` | Python ve web testleri |

## Çalıştırma

**Web sayfası:** `docs/index.html` dosyasını tarayıcıda açmak yeterlidir. Simülasyon tarayıcıda çalışır ve Python sürümüyle aynı rastgele çekilişleri kullanır.

**Streamlit paneli:**

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

Python 3.11 ile denendi. İşlenmiş veri ve parametreler depodadır; panel için `requirements.txt` yeterlidir. Testler, grafikler ve her şeyi baştan üretmek için:

```
pip install -r requirements-dev.txt
python -m dryhorizon.data        # indir ve temizle
python -m dryhorizon.model       # modeli kur
python -m dryhorizon.validate    # bağımsız dönem sınamaları
python -m dryhorizon.scenarios   # 2040 senaryoları
python -m dryhorizon.plots       # grafikler
python -m dryhorizon.web         # web sayfasının verisi (model veya veri değişince yenile)
python -m pytest
node tests/web_sim.test.mjs      # tarayıcı ve Python aynı sonucu veriyor mu
```
