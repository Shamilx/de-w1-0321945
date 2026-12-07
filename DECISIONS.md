# Texniki qərarlar (ID 0321945)

Bu sənəddə layihə boyunca verilən əsas texniki qərarlar, rədd edilən
alternativlər və qərarların əsaslandığı rəqəmlər göstərilir. Bütün rəqəmlər
`results/` qovluğundaki ölçmələrdən götürülüb.

## Qərar 1. Vergüllü onluq kəsrləri düzəltmək

**Seçim:** `amount` dəyəri `float()` ilə oxunmadıqda vergülü nöqtə ilə
əvəz edib sətri saxlamaq (`"7,25"` → `7.25`).

**Rədd edilən variant:** Belə sətirləri atmaq və ya `NaN`/0 kimi qəbul etmək.

**Rəqəmlər:**

- Ədədə çevrilməyən sətir: 3,265 (0.3016%).
- Onların düzgün cəmi: 108,300.85.
- Düzgün ümumi məbləğ: 35,889,047.02.
- Sətirlər atılsa: 35,780,746.17.
- Fərq: 108,300.85 (0.3018%).
- Ən böyük qrup fərqi: `idman / Gəncə` — 5,327.87.

**Səbəb:** Sətirləri atmaq ümumi məbləği 0.3% azaldır və qrup nəticələrini
qərəzli edir. Düzəliş məlumatı tam saxlayır. `csv.reader` vergüllü dəyəri
artıq bir sahə kimi qaytarır; yalnız onluq ayırıcını dəyişmək kifayətdir.

## Qərar 2. Parquet (zstd) və 250,000 sətirlik row group

**Seçim:** Parquet formatı, `compression="zstd"`,
`row_group_size=250_000`.

**Rədd edilən variantlar:** JSON Lines və Parquet (snappy).

**Rəqəmlər:**

| Format | Ölçü | Yazma (s) | Tam oxu (s) | Yalnız `amount` (s) |
|---|---:|---:|---:|---:|
| JSON Lines | 99.69 MB | 12.683 | 6.963 | 6.315 |
| Parquet (snappy) | 9.85 MB | 1.393 | 0.046 | 0.006 |
| Parquet (zstd) | 6.40 MB | 1.296 | 0.045 | 0.007 |

- Zstd faylı CSV-dən 7.2 dəfə kiçikdir (46.12 / 6.40).
- Zstd tam oxunuşu CSV-dən 45 dəfə sürətlidir (2.048 / 0.045).
- Zstd yazma müddəti snappy ilə demək olar ki, eynidir (1.296 s / 1.393 s),
  lakin fayl 9.85 MB əvəzinə 6.40 MB-dır.
- 250,000 sətirlik row group ilə 1,082,455 sətir 5 qrupa bölünür:
  4 × 250,000 + 82,455.

**Səbəb:** Zstd həm ən kiçik faylı verir, həm də oxunuşu snappy-dən geri
qalmır. 250,000 sətirlik row group metadata yükünü çox artırmadan paralel
oxumağa və row group statistikaları ilə predicate pushdown-a imkan verir.

## Qərar 3. Aqreqasiya üçün DuckDB, yaddaş üçün stream

**Seçim:** Təkrar analitik sorğular üçün DuckDB; yaddaş məhdudiyyəti olan
mühit üçün Python stream. Hər iki üsul saxlanılır.

**Rədd edilən variant:** Yalnız pandas ilə işləmək.

**Rəqəmlər:**

| Metod | Vaxt (s) | Pik RSS (MB) | Səhv sətir | Ümumi məbləğ |
|---|---:|---:|---:|---:|
| Python stream | 4.824 | 47.58 | 3,265 | 35,889,047.02 |
| pandas chunksize | 2.733 | 173.40 | 3,265 | 35,889,047.02 |
| DuckDB | 0.288 | 120.73 | 3,265 | 35,889,047.02 |

- DuckDB stream-dən 16.7 dəfə, pandas-dan 9.5 dəfə sürətlidir.
- pandas stream-dən 1.8 dəfə sürətlidir, amma 173.40 MB ilə ən çox yaddaş
  işlədir.
- Stream 47.58 MB ilə ən az yaddaş işlədir.
- Üç metod 24 qrupu 2 onluq dəqiqliklə eyni verir: maksimum fərq 0.000000,
  uyğunsuz qrup 0.

**Səbəb:** DuckDB CSV-ni C++ qatında oxuyub SQL ilə aqreqasiya edir və
təkrar sorğularda ən sürətlidir. Stream yaddaş baxımından ən yaxşıdır və
metodu addım-addım göstərmək üçün sadədir. pandas isə rahatdır, lakin daha
çox yaddaş və vaxt tələb edir.

## Qərar 4. pandas üçün 200,000 sətirlik chunksize

**Seçim:** `pd.read_csv(..., chunksize=200_000, dtype={"amount": "string"},
keep_default_na=False)`.

**Rədd edilən variant:** Bütün faylı bir dəfəyə oxumaq və ya çox kiçik
hissələrlə (məsələn, 10,000 sətir) oxumaq.

**Rəqəmlər:**

- 1,082,455 sətir 6 hissəyə bölünür: 5 × 200,000 + 82,455.
- Pik RSS: 173.40 MB.
- Ümumi vaxt: 2.733 s.
- Düzəlişdən sonra çevrilməyən sətir: 0.

**Səbəb:** 200,000 sətir pandas üçün kifayət qədər böyükdür ki, hər hissənin
əlavə yükü az olsun, eyni zamanda yaddaş idarəolunan hədddə qalsın. Çox
kiçik hissələr dövrlərin sayını artırır; bütöv oxumaq isə yaddaş riskini
artırır. `dtype="string"` və `keep_default_na=False` sayəsində `amount`
mətni itirilmir və `"7,25"` kimi dəyərlər sonradan düzəldilə bilir.

## Qərar 5. Ölçmə üçün 1 istiləşmə və 3 keçid

**Seçim:** Hər format əməliyyatında 1 istiləşmə və 3 ölçmə keçidi;
nəticədə orta və standart sapma hesablanır.

**Rədd edilən variant:** Tək ölçmə keçidi ilə nəticə çıxarmaq.

**Rəqəmlər:**

- Parquet (zstd) tam oxu: orta 0.0454 s, standart sapma 0.0020 s.
- Parquet (zstd) yazma: orta 1.2955 s, standart sapma 0.0100 s.
- JSON Lines yazma: orta 12.683 s, standart sapma 0.683 s.

**Səbəb:** İlk keçid fayl keşini və kitabxana buferlərini qızdırır; tək
ölçmə soyuq effekti və ya təsadüfi gecikməni nəticəyə qata bilər. 3 keçid
orta və standart sapmanı göstərməyə imkan verir, yəni ölçmənin etibarlılığı
görünür.
