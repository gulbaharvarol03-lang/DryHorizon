# DryHorizon

**İstanbul barajları 2040'a kadar hangi koşullarda kritik seviyeye iner?**

Açık verilerle kurulan aylık bir su dengesi modeli, geriye dönük sınama ve Monte Carlo senaryoları.

*A monthly water-balance model of Istanbul's reservoirs with backtesting and Monte Carlo drought scenarios to 2040, built on open data.*

> Bu bir tahmin değil, senaryo karşılaştırma aracıdır. Su yönetimi kararlarında kullanılmamalıdır.

## Sonuç

![Senaryolara göre risk](docs/risk.png)

| Senaryo | Varsayım | 2030 riski | 2040 riski |
|---|---|---|---|
| Mevcut gidiş | Tüketim yılda %1,4 artar (2018-2023 eğilimi) | %60 | %87 |
| Kuraklaşma | + 2040'ta yağış %15 az, buharlaşma %5 fazla | %74 | %99 |
| Tasarruf | Mevcut gidiş + 2035'e kadar %20 tasarruf | %36 | %40 |
| Kuraklaşma + tasarruf | İkisi birlikte | %50 | %78 |

*Risk:* toplam doluluğun o yıl en az bir ay başında %20'nin altında olma olasılığı. %20 eşiği, iklim ve tasarruf oranları resmî değerler değil, proje varsayımlarıdır. Bütün senaryolar **yeni su kaynağı yapılmadığını** varsayar.

## Modele ne kadar güvenilir?

![Geriye dönük sınama](docs/backtest.png)

| Sınama | Model hatası (MAE) | Mevsim ortalaması |
|---|---|---|
| Eğitim, 2011-2018 | 4,6 puan | 11,4 puan |
| 2019-2023, her yıl yeniden kurularak 12 ay | **11,1 puan** | 14,7 puan |
| 2019-2023, beş yıl kesintisiz | **20,6 puan** | 15,0 puan |

- Model bir yıllık ufukta basit mevsim ortalamasını geçiyor, **beş yıllık kesintisiz sınamada ise geçemiyor**. 2020'den sonra barajları olduğundan boş gösteriyor. Olası neden, Melen gibi havza dışı kaynaklardan gelen suyun artması; bu akım açık veride olmadığı için doğrulanamadı.
- Bu yüzden 2040 senaryolarının parametreleri 2011-2023'ün tamamıyla yeniden kestirildi. Bu son sürümün bağımsız bir sınaması yoktur.
- 2016-2023 kontrolünde simülasyon 2,2 kritik yıl bekledi, 1 yıl gerçekleşti. %90 aralığı gözlemlerin tamamını kapsadı, yani aralıklar fazla geniş. Olasılıkları mutlak değil, **senaryolar arası fark** olarak okuyun.
- Sınamalarda gözlenen hava ve tüketim kullanıldı; hava tahmini hatası dahil değildir.
- Veri Şubat 2024'te bitiyor; simülasyon oradan başlar.

## Yöntem

`hacim(t+1) = hacim(t) + akış + aktarım - tüketim`, 0 ile 868,7 milyon m³ arasında.

- **Akış:** tek kovalı toprak nemi modeli (yağış, Hargreaves buharlaşması).
- **Aktarım:** havza dışı su; ölçülmediği için veriden kestirilir.
- **Belirsizlik:** 2000-2023 hava yılları, modelin aylık hataları ve iki aktarım varsayımıyla 2000 simülasyon.

## Veri ve düzeltmeler

| Kaynak | İçerik |
|---|---|
| [İBB Açık Veri](https://data.ibb.gov.tr) (İBB Açık Veri Lisansı) | Günlük baraj doluluğu 2000-2024, tüketim 2011-2024 |
| [NASA POWER](https://power.larc.nasa.gov) | Günlük yağış ve sıcaklık, 41,1 K 28,9 D noktası |

- Doluluk verisinde 2023'ün 130 satırı 0-1 yerine yüzde ölçeğinde; bunların ayın ilk 12 gününe ait olanlarında gün ile ay yer değiştirmiş. Kod ikisini de düzeltir.
- 25 Aralık 2007'deki bir günlük sahte sıçrama ayıklanır.
- Baraj hacimleri doluluk × kapasite ile hesaplanır; İBB'nin 2005-2021 toplam hacim serisiyle ortanca fark 0,04 milyon m³'tür.

## Çalıştırma

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

İşlenmiş veri ve parametreler depodadır. Her şeyi baştan üretmek için:

```
python -m dryhorizon.data        # indir ve temizle
python -m dryhorizon.model       # modeli kur
python -m dryhorizon.validate    # aktarım varsayımlarını karşılaştır
python -m dryhorizon.scenarios   # 2040 senaryoları
python -m dryhorizon.plots       # grafikler
python -m pytest
```
