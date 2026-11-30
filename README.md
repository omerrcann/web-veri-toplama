# Web Veri Toplama Aracı

Web sitelerinden **izin verilen** verileri toplayan, temizleyen, SQLite'ta **fiyat geçmişiyle** saklayan, CSV'ye aktaran ve istatistiksel rapor üreten bir Python veri hattı (pipeline).

```
Web adresi → HTML'i al → Etiketleri ayrıştır → Temizle → SQLite + CSV → İstatistik raporu
```

Hedef olarak, kazıma pratiği için hazırlanmış iki sandbox site kullanılır:

| Site | Teknik | Neden |
|---|---|---|
| [books.toscrape.com](https://books.toscrape.com) | Requests + BeautifulSoup | Statik HTML, 50 kategori, 1000 ürün, sayfalama |
| [quotes.toscrape.com/js](https://quotes.toscrape.com/js/) | Selenium (headless) | İçerik JavaScript ile oluşuyor, `requests` boş sayfa görür |

## Öne çıkanlar

- **Saygılı tarama:** Her istekten önce `robots.txt` kontrol edilir. İstekler arasında bekleme süresi uygulanır (site `Crawl-delay` istiyorsa o kullanılır). 429/5xx hatalarında üstel bekleme ile yeniden denenir. Ayrıca açıklayıcı bir User-Agent gönderilir.
- **Katmanlı mimari:** Ayrıştırıcılar ham metin döndürür. Tip dönüşümü ve doğrulama ayrı bir temizleme katmanında yapılır. Bu sayede her katman tek başına test edilebilir.
- **Veri temizleme:** Fiyat metinleri sayıya çevrilir (`£51.77`, `1.234,50 TL`, bozuk karakter kodlamasından gelen `Â£`). Yıldız puanları (`"Three"` → 3) ve stok bilgisi dönüştürülür, boşluklar düzeltilir, tekrar eden ve geçersiz satırlar atılır.
- **Fiyat geçmişi:** Her çalıştırma bir `run` kaydı açar ve her ürünün o anki fiyatı `snapshots` tablosuna yazılır. Bu sayede SQL ile iki çalıştırma arasındaki fiyat değişimleri bulunur.
- **İstatistiksel analiz:**
  - Kategori bazında betimsel istatistikler
  - Puan ile fiyat arasında **Spearman sıra korelasyonu** (puan sıralı bir değişken olduğu için Pearson yerine)
  - Kategori içinde **IQR (Tukey) kuralıyla** aykırı fiyat tespiti
  - Grafikler
- **Testler:** Ayrıştırıcılar kayıtlı HTML örnekleri üzerinde, temizleme kuralları ve SQL sorguları ise bellek içi SQLite ile test edilir. Testler internet bağlantısı gerektirmez.

## Kurulum

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   |   macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Selenium komutu için bilgisayarda Chrome, Edge veya Firefox kurulu olmalı. Uygun sürücüyü Selenium Manager otomatik olarak bulur.

## Kullanım

```bash
# Tüm kitapları topla → data/books.db + data/books_<zaman>.csv
python -m scraper books

# Hızlı deneme: 3 kategori, kategori başına 1 sayfa
python -m scraper books --max-categories 3 --max-pages 1

# Son çalıştırmadan rapor ve grafikler üret → reports/
python -m scraper report

# JavaScript ile oluşan sayfayı Selenium ile topla → data/quotes_js.csv
python -m scraper quotes --max-pages 3 --browser chrome

# Testler
pytest
```

`books` komutunu farklı zamanlarda tekrar çalıştırırsan rapordaki **"fiyat değişimleri"** bölümü dolar.

## Örnek çıktı

Tam rapor: [`examples/report.md`](examples/report.md) · Örnek veri: [`examples/books_sample.csv`](examples/books_sample.csv)

- 1000 ürün, 50 kategori. Ortalama fiyat £35.07, medyan £35.98.
- Puan ile fiyat arasında anlamlı bir ilişki yok (Spearman ρ = 0.029, p = 0.36). Yani bu sitede yüksek puanlı kitaplar daha pahalı değil.

![Kategoriye göre fiyat](examples/price_by_category.png)
![Fiyat dağılımı](examples/price_distribution.png)

## Proje yapısı

```
scraper/
├── fetcher.py    # robots.txt, rate limit, retry: HTTP katmanı
├── parsers.py    # HTML → ham kayıtlar (BeautifulSoup)
├── books.py      # kategori ve sayfa gezintisi
├── dynamic.py    # Selenium ile JS sayfaları
├── cleaning.py   # tip dönüşümü, doğrulama, tekrar temizliği (Pandas)
├── storage.py    # SQLite şeması, fiyat geçmişi, CSV dışa aktarma
├── analysis.py   # istatistikler, aykırı değerler, grafikler, rapor
└── __main__.py   # komut satırı arayüzü
tests/            # çevrimdışı birim testleri ve HTML örnekleri
```

### Veritabanı şeması

```
runs(id, source, started_at, item_count)
products(id, url UNIQUE, title, category, rating, first_seen)
snapshots(run_id → runs, product_id → products, price, in_stock)
```

## Etik ve yasal not

Bu araç yalnızca kazımaya izin veren siteler için tasarlanmıştır. Başka bir siteye uyarlamadan önce sitenin **kullanım koşullarını** ve `robots.txt` dosyasını oku. Bekleme süresini düşürme ve kişisel veri toplama.

## Teknolojiler

Python · Requests · BeautifulSoup (lxml) · Selenium · Pandas · SQLite · SciPy · Matplotlib · pytest
