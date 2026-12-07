# AI istifadəsi

## Bəyanat

Bu layihədə AI alətindən istifadə olunub. Aşağıda hansı alətin işlədildiyi,
hansı işlərin AI tərəfindən görüldüyü və nəticələrin necə yoxlanıldığı
qeyd olunur.

## Alətlər

- Model: DeepSeek V4.1 Flash Free
- Agent mühiti: OpenCode
- Əməliyyat sistemi: Windows (PowerShell)
- Əsas kitabxanalar: Python 3.13.2, pandas 3.0.3, PyArrow 25.0.1,
  DuckDB 1.5.5, psutil 7.2.2, Pillow 12.1.1
- Digər: Git, GitHub CLI

## AI-ın rolu

1. `gen_w1.py` generatorunun oxunaqlı versiyasını yazdı və davranışın
   dəyişmədiyini SHA256 ilə yoxladı.
2. `src/` qovluğundaki skriptləri yazdı: stream aqreqasiyası, format
   çevrilməsi, pandas, DuckDB, səhv sətir analizi və müqayisə.
3. Ölçmə köməkçisini (`measurement.py`) və ortaq konfiqurasiyanı
   (`config.py`) yazdı.
4. Skriptləri real dataset üzərində işlətdi və `results/` fayllarını
   yaratdı.
5. Terminal çıxışlarını toplayıb PNG ekran görüntülərinə çevirdi
   (`tools/` qovluğu).
6. Sənədlərin ilkin variantlarını hazırladı.

Dataset AI tərəfindən uydurulmayıb. O, müəllimin generatoru ilə yaradılıb və
əvvəlki faylla bayt-bayt eyni olduğu yoxlanılıb. Bütün rəqəmlər real
icradan gəlir: 1,082,455 sətir, 46.12 MB CSV, 3,265 vergüllü sətir və
35,889,047.02 ümumi məbləğ.

## Yoxlama

- Hər skript əl ilə işə salınıb və çıxışı `results/` faylları ilə
  müqayisə edilib.
- Üç metodun nəticəsi 24 qrup üzrə tutuşdurulub; maksimum fərq 0.000000,
  uyğunsuz qrup sayı 0.
- Ekran görüntüləri əl ilə yazılmayıb; `tools/capture_screenshots.py`
  real əmrləri işlədir, `tools/render_terminal.py` çıxışı PNG-ə çevirir.
- Hər ekran görüntüsündə `whoami`, `date` və `Tələbə ID: 0321945` var.

## Kodun əsas hissələri

- `gen_w1.py`: `int(sys.argv[1])` ilə seed qurulur, sətir sayı
  `800_000 + (student_id * 7919) % 400_000` düsturu ilə hesablanır.
- `stream_aggregation.py`: fayl `csv.reader` ilə sətir-sətir oxunur,
  cəmlər `(category, store)` açarı ilə `defaultdict`-da toplanır.
- `format_conversion.py`: PyArrow CSV-ni mətn kimi oxuyur, `amount`-daki
  vergülü nöqtəyə çevirir, Parquet-i `row_group_size=250_000` ilə yazır.
- `pandas_aggregation.py`: `chunksize=200_000` ilə hissə-hissə oxuyur,
  `to_numeric(..., errors="coerce")` ilə səhv sətirləri sayır.
- `duckdb_aggregation.py`: `read_csv(..., all_varchar=true)` və
  `TRY_CAST` ilə eyni hesablamanı SQL-də edir.

## Qeyd

Bu sənəd AI istifadəsini olduğu kimi göstərir. Əgər kod və ya dataset
dəyişdirilərsə, `results/` faylları və sənədlərdəki rəqəmlər yenidən
yenilənməlidir.
