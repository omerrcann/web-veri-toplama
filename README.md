# Web Veri Toplama Aracı

[![Open in Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://web-veri-toplama-ta6297h8bjnbmaj5gkmdjv.streamlit.app/)

Uygulamayı kurmadan denemek istersen **[canlı demoya buradan](https://web-veri-toplama-ta6297h8bjnbmaj5gkmdjv.streamlit.app/)** ulaşabilirsin. Uzun süre kimse girmediyse uygulama uyku modunda olabilir, açılması yarım dakika kadar sürebilir.

Web kazıma (scraping) öğrenmek için başladığım bir proje. Amacım sadece bir sayfadan veri çekmek değil, bu verinin toplanıp temizlenmesinden saklanıp analiz edilmesine kadar giden yolu baştan sona kurmaktı.

```
Web adresi → HTML'i al → Etiketleri ayrıştır → Temizle → SQLite + CSV → Küçük bir istatistik raporu
```

## Hangi verilerle çalıştım?

Gerçek bir sitenin kurallarını çiğnemek istemediğim için, kazıma pratiği yapılsın diye hazırlanmış iki alıştırma sitesini kullandım:

- **[books.toscrape.com](https://books.toscrape.com):** Sahte bir kitapçı. 50 kategoride 1000 kitap var. Requests ve BeautifulSoup ile topladım.
- **[quotes.toscrape.com/js](https://quotes.toscrape.com/js/):** İçeriği JavaScript ile yüklenen bir sayfa. `requests` burada boş sayfa görüyor, o yüzden Selenium'u denemek için kullandım.

Kitapçıdaki fiyatlar ve puanlar rastgele üretilmiş. Analiz sonuçlarını bunu bilerek okumak gerekiyor.

## Neler yaptım?

**Siteyi yormadan veri çekmek.** Her istekten önce sitenin `robots.txt` dosyasına bakılıyor. İstekler arasında en az bir saniye bekleniyor. Sunucu hata verirse birkaç kez tekrar deneniyor.

**Kodu katmanlara ayırmak.** HTML'den veriyi çeken kısım ile o veriyi temizleyen kısım ayrı dosyalarda. Böylece site tasarımı değişse bile sadece bir dosyayı güncellemek yetiyor. Her parçayı ayrı ayrı test etmek de kolaylaşıyor.

**Veriyi temizlemek.** Bu kısımda en çok vaktimi şunlar aldı:
- `£51.77` ya da `1.234,50 TL` gibi fiyat metinlerini sayıya çevirmek.
- Karakter kodlaması yüzünden `£` işaretinin `Â£` olarak bozulmasını düzeltmek.
- `"Three"` gibi yazıyla verilen puanları 3'e dönüştürmek.

**Fiyat geçmişi tutmak.** Her çalıştırmada fiyatlar SQLite'a yeni kayıt olarak ekleniyor, eskilerin üzerine yazılmıyor. Böylece iki çalıştırma arasında hangi ürünün fiyatının değiştiği SQL ile bulunabiliyor. Alıştırma sitesinde fiyatlar sabit olduğu için bu özelliği sahte verili testlerle doğruladım.

**Küçük bir analiz.** Toplanan veriden kısa bir rapor çıkıyor:
- Kategorilere göre fiyat özetleri.
- Puan ile fiyat arasındaki ilişki. Puan sıralı bir değişken olduğu için Pearson yerine Spearman korelasyonu kullandım.
- Her kategori içinde IQR kuralıyla aykırı fiyatlar.

## Çıkan sonuçlar

- 1000 kitap ve 50 kategori toplandı. Ortalama fiyat £35.07, medyan £35.98.
- Puan ile fiyat arasında anlamlı bir ilişki çıkmadı (Spearman ρ = 0.029, p = 0.36). Fiyatlar rastgele üretildiği için bu beklediğim bir sonuçtu.

Tam rapor [`examples/report.md`](examples/report.md) dosyasında. Örnek veri ise [`examples/books_sample.csv`](examples/books_sample.csv) dosyasında.

![Kategoriye göre fiyat](examples/price_by_category.png)
![Fiyat dağılımı](examples/price_distribution.png)

## Arayüz

Sonuçları komut satırı dışında da görebilmek için küçük bir Streamlit arayüzü ekledim. Arayüzde neler var:
- Daha önce topladığım 1000 kitabı filtreleyip inceleyebilir ve CSV olarak indirebilirsin.
- Grafiklere ve istatistiklere bakabilirsin.
- Birkaç kategoriyi o an canlı olarak tarayabilirsin.

Canlı taramada siteyi yormamak için en fazla 10 kategori ve kategori başına 3 sayfa seçilebiliyor. Selenium kısmı arayüzde yok, sadece komut satırından çalışıyor.

## Çalıştırmak istersen

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py      # arayüz
```

Komut satırından da kullanılabiliyor:

```bash
python -m scraper books                                # tüm kitaplar (yaklaşık 1-2 dakika sürüyor)
python -m scraper books --max-categories 3 --max-pages 1  # kısa bir deneme
python -m scraper report                               # rapor ve grafikler
python -m scraper quotes --max-pages 3                 # Selenium örneği (Chrome, Edge ya da Firefox gerekiyor)
pytest                                                 # testler
```

Çıktılar `data/` ve `reports/` klasörlerine yazılıyor.

## Proje yapısı

```
scraper/
├── fetcher.py    # robots.txt kontrolü, bekleme ve tekrar deneme
├── parsers.py    # HTML'den ham veriyi çıkarma (BeautifulSoup)
├── books.py      # kategoriler ve sayfalar arasında gezinme
├── dynamic.py    # Selenium ile JavaScript sayfaları
├── cleaning.py   # temizleme ve tip dönüşümleri (Pandas)
├── storage.py    # SQLite, fiyat geçmişi, CSV
├── analysis.py   # istatistikler ve grafikler
└── __main__.py   # komut satırı
streamlit_app.py  # arayüz
tests/            # internet gerektirmeyen testler
```

## Bu projeden öğrendiklerim

- HTML yapısını okumak ve doğru CSS seçicilerini bulmak.
- Bir siteden veri çekerken nelere dikkat etmek gerektiği: robots.txt, istek hızı, kullanım koşulları.
- Ham verinin ne kadar dağınık gelebileceği. Projenin en çok vakit alan kısmı temizleme oldu.
- Sitenin kaydedilmiş bir kopyasıyla, internete bağlanmadan test yazmak.

## İleride eklemek istediklerim

- Fiyatı gerçekten değişen, kazımaya izin veren bir kaynak eklemek. Böylece fiyat takibi anlamlı sonuç verir.
- Taramayı belirli aralıklarla otomatik çalıştırmak.
- Arayüzde fiyat geçmişini de gösterebilmek.

## Not

Bu araç alıştırma siteleri için yazıldı. Başka bir siteye uyarlarken o sitenin kullanım koşullarına ve `robots.txt` dosyasına bakmak, istekleri yavaş tutmak ve kişisel veri toplamamak gerekiyor.

**Kullandıklarım:** Python, Requests, BeautifulSoup, Selenium, Pandas, SQLite, SciPy, Matplotlib, pytest
