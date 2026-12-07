# de-w1-0321945

Tələbə: Şamil Şəmiyev
Tələbə ID: 0321945
Qrup: M656a1
Tarix: 2026-12-07

## Tapşırıq nə idi

Böyük bir satış CSV-si yaratmaq, onu pandas olmadan oxumaq, başqa
formatlara çevirmək və eyni hesablamanı pandas və DuckDB ilə də edib
nəticələri müqayisə etmək.

Hesablama sadədir: hər kateqoriya və hər mağaza üzrə satışların cəmi.
6 kateqoriya və 4 mağaza olduğu üçün cəmi 24 qrup alınır.

## Nə etdim

1. Generatorla dataset yaratdım.
2. Faylı pandas olmadan sətir-sətir oxudum və cəmlədim.
3. CSV-ni JSON Lines və Parquet formatlarına çevirdim və ölçdüm.
4. Eyni hesablamanı pandas və DuckDB ilə də etdim.
5. Üç nəticəni müqayisə etdim.

## Qovluqlar

```text
de-w1-0321945/
├── data/            data (git-ə düşmür)
├── outputs/         JSONL və Parquet faylları (git-ə düşmür)
├── results/         kiçik nəticə faylları
├── screenshots/     terminal ekran görüntüləri
├── src/             kod
├── tools/           ekran görüntüsü skriptləri
├── gen_w1.py        generator
├── requirements.txt
├── README.md
├── REPORT.md
├── DECISIONS.md
└── AI_USAGE.md
```

## Data

```powershell
python gen_w1.py 0321945
```

Fayl `data/sales_321945.csv` adı ilə yaranır. Səbəb: generator ID-ni
`int()` ilə oxuyur, `int("0321945")` isə `321945` olur.

Nəticə: 1,082,455 sətir və 46.12 MB.

## Quraşdırma

```powershell
python -m pip install -r requirements.txt
```

## İşə salma

```powershell
python src/stream_aggregation.py
python src/format_conversion.py
python src/pandas_aggregation.py
python src/duckdb_aggregation.py
python src/bad_row_analysis.py
python src/compare_methods.py
```

Hər skript öz nəticəsini `results/` qovluğuna yazır.

## Nəticələr

### Formatların müqayisəsi

| Format | Ölçü | Tam oxu | Yalnız `amount` |
|---|---:|---:|---:|
| CSV | 46.12 MB | 2.048 s | 2.034 s |
| JSON Lines | 99.69 MB | 6.963 s | 6.315 s |
| Parquet (snappy) | 9.85 MB | 0.046 s | 0.006 s |
| Parquet (zstd) | 6.40 MB | 0.045 s | 0.007 s |

Ən kiçik fayl Parquet (zstd)-dir: 6.40 MB. Yəni CSV-dən 7 dəfə,
JSON Lines-dan 15 dəfə kiçikdir. Oxunması da ən sürətlidir.

### Üç metodun müqayisəsi

| Metod | Vaxt | Pik RSS | Səhv sətir | Ümumi məbləğ |
|---|---:|---:|---:|---:|
| Python stream | 4.824 s | 47.58 MB | 3,265 | 35,889,047.02 |
| pandas (chunksize) | 2.733 s | 173.40 MB | 3,265 | 35,889,047.02 |
| DuckDB | 0.288 s | 120.73 MB | 3,265 | 35,889,047.02 |

Üçü də eyni nəticəni verdi. 24 qrup üzrə maksimum fərq 0.000000,
uyğunsuz qrup sayı 0-dır.

### Vergüllü sətirlər

Faylda 3,265 sətirdə `amount` `"7,25"` kimi vergüllə yazılıb. Həmin
sətirlər atılmır, vergül nöqtəyə çevrilir. Onların düzgün cəmi
108,300.85-dir. Əgər atılsaydı, ümumi məbləğ 35,780,746.17 olardı,
yəni 0.3% az. Ona görə düzəltmək lazımdır.

## Ekran görüntüləri

Hər şəklin yuxarısında `whoami`, `date` və `Tələbə ID: 0321945` var.
Şəkillər terminal çıxışından yaradılıb.

| # | Fayl | Nə göstərir |
|---|---|---|
| 1 | [01_muhit.png](screenshots/01_muhit.png) | Python və paket versiyaları |
| 2 | [02_data.png](screenshots/02_data.png) | Faylın ölçüsü, sətir sayı, ilk sətirlər |
| 3 | [03_stream.png](screenshots/03_stream.png) | Stream aqreqasiyası |
| 4 | [04_formats.png](screenshots/04_formats.png) | Format benchmark |
| 5 | [05_pandas.png](screenshots/05_pandas.png) | pandas chunksize |
| 6 | [06_duckdb.png](screenshots/06_duckdb.png) | DuckDB sorğusu |
| 7 | [07_bad_rows.png](screenshots/07_bad_rows.png) | Vergüllü sətirlərin təsiri |
| 8 | [08_compare.png](screenshots/08_compare.png) | Üç metodun müqayisəsi |

## Sənədlər

- [REPORT.md](REPORT.md) — format seçimi, CSV-də vergül məsələsi, səhv sətirlər
- [DECISIONS.md](DECISIONS.md) — qərarlar və rədd edilən variantlar
- [AI_USAGE.md](AI_USAGE.md) — AI istifadəsi
- [results/](results/) — bütün nəticə faylları

## Qısa nəticə

Bu data üçün saxlamağa ən yaxşı format Parquet (zstd)-dir. Ən sürətli
hesablama DuckDB ilə alınır. Ən az yaddaş isə pandas-sız stream üsulunda
işlənir. Vergüllü `amount` sətirlərini düzəltmək vacibdir, çünki əks
halda ümumi məbləğ 0.3% səhv çıxır.

Qeyd: `data/` və `outputs/` qovluqları, eləcə də `*.csv`, `*.jsonl` və
`*.parquet` faylları `.gitignore` ilə bağlanıb. Repoda yalnız kod, kiçik
nəticə faylları və ekran görüntüləri var.
