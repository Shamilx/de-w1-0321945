# Hesabat (ID 0321945)

Tələbə: Şamil Şəmiyev
Qrup: M656a1
Tarix: 2026-12-07

## 1. Dataset

`python gen_w1.py 0321945` əmri `data/sales_321945.csv` faylını yaradır.
Fayl adında `321945` yazılır, çünki generator ID-ni `int()` ilə oxuyur və
`int("0321945")` dəyəri `321945` olur.

Dataset göstəriciləri:

| Göstərici | Dəyər |
|---|---:|
| Sətir sayı (başlıqdan başqa) | 1,082,455 |
| Fayl ölçüsü | 46.12 MB (46,120,001 bayt) |
| Tarix aralığı | 2026-01-01 — 2026-11-28 |
| Qrup sayı | 24 (6 kateqoriya × 4 mağaza) |

Fayl əvvəlki versiya ilə bayt-bayt eynidir. SHA256:
`21A01DF71CC85514F4B2F038B2F2FDD559ECFF62832E0519D802554D9E92F729`.

## 2. (a) Ən səmərəli format

Ölçmə qaydası: hər əməliyyat üçün 1 istiləşmə və 3 ölçmə keçidi.
Cədvəldə 3 keçidin ortası verilir. MB = 10^6 bayt.

| Format | Ölçü | Yazma (s) | Tam oxu (s) | Yalnız `amount` (s) |
|---|---:|---:|---:|---:|
| CSV | 46.12 MB | — | 2.048 | 2.034 |
| JSON Lines | 99.69 MB | 12.683 | 6.963 | 6.315 |
| Parquet (snappy) | 9.85 MB | 1.393 | 0.046 | 0.006 |
| Parquet (zstd) | 6.40 MB | 1.296 | 0.045 | 0.007 |

Ən səmərəli format Parquet (zstd)-dir. O, CSV-dən 7.2 dəfə kiçikdir
(46.12 / 6.40) və tam oxunuşu CSV-dən təxminən 45 dəfə sürətlidir
(2.048 / 0.045). Yalnız `amount` sütunu oxunduqda fərq daha da artır:
CSV 2.034 s, zstd Parquet 0.007 s. JSON Lines həm ən böyük fayldır
(99.69 MB), həm də ən yavaş yazılır və oxunur; bu dataset üçün uyğun deyil.
Snappy ilə zstd oxuma sürətinə görə demək olar ki, eynidir, lakin zstd
9.85 MB əvəzinə 6.40 MB yer tutur.

## 3. (b) Vergüllü `store` dəyərləri və RFC 4180

`store` sütununda `"Bakı, Nərimanov"` kimi vergül saxlayan dəyər var.
CSV standartı (RFC 4180) belə halda sahəni ikiqat dırnaq içində yazır:

```csv
5,idman,"Bakı, Nərimanov",9.05,2026-03-11
```

Dırnaq içindəki vergül sahənin bir hissəsidir, sütun ayırıcısı deyil.
Buna görə sütunlar sürüşmür. `csv.reader`, PyArrow-un CSV oxuyucusu və
DuckDB RFC 4180 qaydasını tətbiq edir və sətri 5 sahə kimi oxuyur.
Datasetdə belə `store` dəyəri olan 270,615 sətir var.

Eyni qayda `amount` üçün də keçərlidir: `"7,25"` kimi 3,265 sətir də
dırnaq içindədir. Yazma zamanı `newline=""` istifadə olunur ki, Windows-da
əlavə `\r` simvolu yaranmasın.

## 4. (c) Ədədə çevrilməyən sətirlər və onların təsiri

`float("7,25")` Python-da `ValueError` verir, çünki onluq ayırıcı kimi
nöqtə gözləyir. Datasetdə belə sətir 3,265-dir (ümumi sətirlərin 0.3016%-i).

| Göstərici | Dəyər |
|---|---:|
| Ədədə çevrilməyən sətir | 3,265 (0.3016%) |
| Onların düzgün cəmi | 108,300.85 |
| Düzgün ümumi məbləğ | 35,889,047.02 |
| Sətirlər atılsa | 35,780,746.17 |
| Fərq | 108,300.85 (0.3018%) |
| Ən böyük qrup fərqi | `idman / Gəncə`: 5,327.87 |

Düzəliş üsulu: `amount_text.replace(",", ".")` ilə vergülü nöqtəyə çevirib
yenidən `float()` etmək. Sətirləri atmaq olmaz, çünki bu, ümumi məbləği
108,300.85 azaldır və qrup nəticələrini qərəzli edir. Ən böyük təsir
`idman / Gəncə` qrupundadır: 5,327.87.

## 5. Üç metodun müqayisəsi

| Metod | Vaxt (s) | Pik RSS (MB) | Səhv sətir | Ümumi məbləğ |
|---|---:|---:|---:|---:|
| Python stream | 4.824 | 47.58 | 3,265 | 35,889,047.02 |
| pandas chunksize | 2.733 | 173.40 | 3,265 | 35,889,047.02 |
| DuckDB | 0.288 | 120.73 | 3,265 | 35,889,047.02 |

DuckDB stream-dən 16.7 dəfə, pandas-dan 9.5 dəfə sürətlidir. pandas
stream-dən 1.8 dəfə sürətlidir, lakin ən çox yaddaş işlədir (173.40 MB).
Stream ən az yaddaş işlədir (47.58 MB), çünki faylı hissə-hissə oxuyur
və heç bir hissəni yaddaşda saxlamır.

Üç metod 24 qrupu 2 onluq dəqiqliklə eyni verir: maksimum fərq 0.000000,
uyğunsuz qrup sayı 0. Sətir sayı, səhv sətir sayı və ümumi məbləğ də eynidir.

## 6. Əlavə alətlər

Parquet faylında 5 row group var: 4 × 250,000 sətir + 82,455 sətir.
Hər row group üçün `amount` sütununun minimum və maksimumu metadata-da
saxlanılır (məsələn, birinci qrupda 0.18–1,483.38). Bu statistikalar
predicate pushdown üçün istifadə olunur: sorğu yalnız aid row group-ları
oxuyur. Zstd faylı 6.40 MB, snappy faylı 9.85 MB-dır; ikisi də
`parquet-cpp-arrow 25.0.1` ilə yaradılıb.

DuckDB-də `DESCRIBE SELECT * FROM read_csv(..., all_varchar=true)` bütün
sütunları `VARCHAR` göstərir. `all_varchar` verilməzsə DuckDB `id` sütununu
`BIGINT`, `sold_at` sütununu `DATE`, `amount` sütununu isə `VARCHAR` kimi
çıxarır, çünki vergüllü dəyərlər səbəbindən `amount`-u rəqəm kimi
müəyyən etmək mümkün deyil. pandas isə tam faylı oxuyanda `id`-ni `int64`,
qalan sütunları `str` kimi çıxarır. Ona görə hər iki skriptdə tiplər açıq
şəkildə verilir və `amount` əvvəlcə mətn kimi oxunub sonra təmizlənir.

## 7. Nəticə

Bu dataset üçün ən yaxşı saxlama formatı Parquet (zstd), ən sürətli
aqreqasiya üsulu DuckDB-dir. Ən az yaddaş tələb edən üsul Python
stream-dir. Vergüllü onluq kəsrləri düzəltmək vacibdir: əks halda ümumi
məbləğ 0.3% azalır və qrup nəticələri səhv olur.
