# E-Commerce Analytics Platform: ClickHouse + Medallion Architecture + Spring Boot

Proyek *end-to-end analytics engineering*: data mentah e-commerce → **Bronze → Silver → Gold (star schema + data mart)** di **ClickHouse** → dashboard **Spring Boot**.
Semua transformasi ditulis sebagai SQL murni (ELT di dalam warehouse), diorkestrasi Python, dan dijaga oleh data quality checks otomatis.

## Arsitektur

```mermaid
flowchart LR
    A[CSV mentah<br/>customers, products,<br/>orders, order_items] -->|Python load| B[(BRONZE<br/>raw, String,<br/>append-only + lineage)]
    B -->|SQL: clean, cast,<br/>dedup, standardize| C[(SILVER<br/>typed, deduplicated)]
    C -->|SQL: model| D[(GOLD<br/>star schema)]
    D --> E[(GOLD<br/>data marts)]
    E -->|JDBC| F[Spring Boot<br/>REST API]
    F --> G[Dashboard<br/>Chart.js]
    H[Data quality checks<br/>meta.dq_results] -.-> C
    H -.-> D
    H -.-> E
```

| Layer | Database | Isi | Aturan |
|---|---|---|---|
| Bronze | `bronze` | Salinan mentah, semua kolom `String`, plus `_source_file`, `_batch_id`, `_ingested_at` | Append-only, tidak ada transformasi, TTL 180 hari |
| Silver | `silver` | Tipe benar, trim/lowercase, status & pembayaran distandarisasi, duplikat dibuang, baris invalid ditolak | Full refresh, idempotent |
| Gold | `gold` | `dim_date`, `dim_customer`, `dim_product`, `fact_sales` + 6 data mart | Revenue hanya dari order `completed` |
| Meta | `meta` | `pipeline_runs` (status + durasi per stage), `dq_results` (hasil DQ per run) | Observability pipeline |

## Model data (Gold)

```mermaid
erDiagram
    dim_date     ||--o{ fact_sales : date_key
    dim_customer ||--o{ fact_sales : customer_id
    dim_product  ||--o{ fact_sales : product_id
    fact_sales {
        UInt32 order_item_id PK
        UInt32 order_id
        UInt32 date_key FK
        UInt32 customer_id FK
        UInt32 product_id FK
        string status
        string payment_method
        UInt16 quantity
        Decimal gross_revenue
        Decimal discount_amount
        Decimal net_revenue
        Decimal cost_amount
        Decimal gross_profit
    }
```

Grain `fact_sales`: **1 baris = 1 item dalam 1 order**.

### ERD lengkap

![ERD lengkap E-Commerce Analytics](docs/erd-ecommerce.svg)

Diagram merangkum relasi PostgreSQL (`customers` → `orders` → `order_items`, serta `products` → `order_items`), CDC Debezium/Kafka, tabel Bronze dan Silver, star schema Gold, keenam data mart, metadata pipeline, serta dashboard. Ikon dan warna membedakan database sumber, stream CDC, layer medallion, dan konsumsi BI. Label PK/FK di ClickHouse menunjukkan join logis, bukan constraint yang ditegakkan oleh engine.

| Data mart | Grain | Menjawab pertanyaan |
|---|---|---|
| `mart_daily_sales` | hari | Bagaimana tren harian, berapa order selesai / batal / retur? |
| `mart_monthly_kpi` | bulan | Revenue, margin, AOV, cancel rate, **pertumbuhan MoM** (window function `lagInFrame`) |
| `mart_category_performance` | bulan × kategori | Kategori mana yang tumbuh dan paling untung? |
| `mart_product_performance` | produk | Produk terlaris (rank via `row_number`) |
| `mart_customer_rfm` | pelanggan | Segmen Champions / Loyal / At Risk / Lost (skor RFM 1-5) |
| `mart_province_sales` | provinsi | Dari wilayah mana revenue datang? |

## Struktur folder

```
.
├── docker-compose.yml          # ClickHouse + optional CDC services
├── Dockerfile.cdc-consumer     # Kafka-to-ClickHouse CDC bridge
├── Makefile                    # make up / pipeline / dq / dashboard
├── requirements.txt
├── .env.example
├── config/debezium/            # PostgreSQL connector template
├── docker/postgres/init/       # CDC source schema and replication role
├── data/raw/                   # CSV hasil generator (di-ignore git)
├── etl/
│   ├── config.py               # koneksi + kontrak skema sumber
│   ├── db.py                   # client ClickHouse + runner file SQL
│   ├── generate_data.py        # data sintetis Indonesia + data kotor
│   ├── load_bronze.py          # CSV -> bronze
│   ├── transform_silver.py     # bronze -> silver
│   ├── build_gold.py           # silver -> gold (dim, fact, marts)
│   ├── data_quality.py         # 12 checks lintas layer
│   ├── cdc_consumer.py         # Kafka -> ClickHouse Bronze
│   └── run_pipeline.py         # orkestrator + run logging
├── sql/
│   ├── 00_init/                # database + tabel meta
│   ├── 01_bronze/ddl.sql
│   ├── 02_silver/{ddl,transform}.sql
│   ├── 03_gold/{ddl,load_core,load_marts}.sql
│   └── 04_cdc/ddl.sql
└── dashboard/                  # Spring Boot 3 (Java 17)
    ├── pom.xml
    └── src/main/
        ├── java/com/portfolio/analytics/
        │   ├── controller/AnalyticsController.java
        │   ├── repository/AnalyticsRepository.java
        │   └── model/Models.java
        └── resources/{application.yml, static/index.html}
```

## Cara menjalankan

Prasyarat: Docker Desktop (atau Docker Engine) dengan Docker Compose v2. Python, Java, dan Maven tidak perlu dipasang di host; pipeline, CDC consumer, dan dashboard dijalankan dari container.

```powershell
# 1. Build dan jalankan ClickHouse + dashboard.
docker compose up -d --build --wait

# 2. Jalankan pipeline batch sebagai container sekali jalan.
docker compose --profile tools run --rm etl etl.run_pipeline
```

Dashboard: http://localhost:8080. CSV hasil generate disimpan di `data/raw` pada host melalui bind mount, sedangkan database ClickHouse tersimpan di Docker volume `ch_data`. Untuk mengulang pipeline: `docker compose --profile tools run --rm etl etl.run_pipeline --regenerate`. Stage tertentu juga bisa dijalankan, misalnya `docker compose --profile tools run --rm etl etl.run_pipeline --stages silver gold dq`.

Service utama (`clickhouse`, `dashboard`) berjalan secara default. ETL runner hanya berjalan saat dipanggil melalui profile `tools`; CDC services diaktifkan melalui profile `cdc`. `docker compose down` menghentikan container tanpa menghapus data volume.

Endpoint API metrik menerima filter tanggal opsional (`from` dan `to`, format `YYYY-MM-DD`), misalnya `/api/kpi?from=2026-01-01&to=2026-01-31`. Endpoint lain: `/api/monthly`, `/api/categories`, `/api/top-products?limit=10`, `/api/rfm-segments`, dan `/api/provinces`. `/api/status` menampilkan status run pipeline dan waktu pembaruan Gold terakhir; `/api/cdc/recent?limit=12` menampilkan event CDC terbaru.

Dashboard menyediakan filter semua waktu, 30 hari terakhir, tahun ini, dan rentang tanggal kustom. Panel event CDC melakukan polling setiap 5 detik, sedangkan metrik Gold diperbarui saat tombol **Perbarui metrik** ditekan. Event yang sudah masuk Bronze belum otomatis memperbarui Gold—jalankan transformasi pipeline sebelum mengharapkan perubahan angka KPI.

## CDC lokal dengan PostgreSQL, Debezium, dan Kafka

Mode ini menambahkan sumber transaksi PostgreSQL. CSV dan pipeline batch tetap tersedia. Untuk demo lokal, PostgreSQL di-seed dari tabel Silver yang sudah dibangun oleh pipeline batch; perubahan berikutnya harus dilakukan di PostgreSQL agar tertangkap Debezium.

Jalankan dari PowerShell di root proyek:

```powershell
# Buat data awal di ClickHouse jika belum pernah dilakukan.
docker compose --profile tools run --rm etl etl.run_pipeline

# Hanya jika sebelumnya sudah menjalankan CDC versi Kafka Engine:
docker restart ch-analytics
docker exec ch-analytics clickhouse-client --user default --password clickhouse --query "DROP VIEW IF EXISTS bronze.mv_kafka_cdc_events"
docker exec ch-analytics clickhouse-client --user default --password clickhouse --query "DROP TABLE IF EXISTS bronze.kafka_cdc_events"

# Jalankan PostgreSQL, Kafka, Debezium, consumer, Kafka UI, ClickHouse, dan dashboard.
docker compose --profile cdc up -d --build --wait
# Buka Kafka UI: http://localhost:8084

# Siapkan tabel CDC, seed PostgreSQL, dan daftarkan connector menggunakan ETL container.
docker compose --profile tools run --rm etl etl.run_pipeline --stages cdc-init
docker compose --profile cdc --profile tools run --rm etl etl.seed_postgres
docker compose --profile cdc --profile tools run --rm etl etl.register_debezium

# Tunggu sampai snapshot Debezium masuk ke bronze.cdc_events, lalu refresh mart.
docker exec ch-analytics clickhouse-client --user default --password clickhouse --query "SELECT topic, count() FROM bronze.cdc_events GROUP BY topic ORDER BY topic"
docker compose --profile tools run --rm etl etl.run_pipeline --source cdc --stages silver gold dq
```

Debezium melakukan snapshot awal setelah connector didaftarkan. `cdc-clickhouse-consumer` mengambil event Kafka dan menyimpannya ke Bronze; offset Kafka baru di-commit setelah insert ClickHouse berhasil. Ini menghindari Kafka Engine ClickHouse yang gagal bernegosiasi dengan broker pada ClickHouse 24.8. Setiap perubahan berikutnya dibuat pada PostgreSQL, bukan pada CSV/ClickHouse. Contoh uji update satu order completed:

Di Kafka UI pilih cluster **local**, lalu buka **Topics** dan pilih `ecommerce.public.customers`, `ecommerce.public.products`, `ecommerce.public.orders`, atau `ecommerce.public.order_items` untuk melihat event. Tab **Consumer Groups** menampilkan `clickhouse-cdc-consumer-v1`. UI ini tanpa autentikasi dan ditujukan untuk pemakaian lokal saja.

```powershell
docker exec pg-ecommerce-cdc psql -U ecommerce -d ecommerce -c "UPDATE public.orders SET status = 'cancelled' WHERE order_id = (SELECT min(order_id) FROM public.orders WHERE status = 'completed')"
```

Setelah event sampai ke ClickHouse, jalankan kembali:

```powershell
docker compose --profile tools run --rm etl etl.run_pipeline --source cdc --stages silver gold dq
```

Periksa status connector di `http://localhost:8083/connectors/ecommerce-postgres/status`. Mode awal ini menyimpan event CDC append-only di Bronze dan membangun ulang Silver/Gold saat `cdc-refresh` dijalankan; jadwalkan perintah refresh jika ingin tampilan diperbarui otomatis. Retensi/kompaksi event dan pengamanan kredensial perlu ditata sebelum penggunaan produksi. Password default di Compose hanya untuk demo lokal.

Cek hasil langsung di ClickHouse:

```bash
docker exec -it ch-analytics clickhouse-client --password clickhouse
SELECT * FROM meta.pipeline_runs ORDER BY started_at DESC LIMIT 10;
SELECT check_name, passed, actual FROM meta.dq_results ORDER BY checked_at DESC LIMIT 12;
```

## Data kotor yang sengaja disuntikkan (dan cara Silver menanganinya)

| Masalah di sumber | Penanganan di Silver |
|---|---|
| Baris duplikat (customers, orders, order_items) | `ORDER BY key, _ingested_at DESC LIMIT 1 BY key` |
| Email huruf besar / berspasi, nama kapital semua | `lower(trim())`, `initcap()` |
| Kota kosong | diganti `Unknown` |
| Gender `M`, `male`, `Pria`, ... | dipetakan ke `Male` / `Female` / `Unknown` |
| Status `Completed`, `canceled`, `done`, ... | dipetakan ke 4 status baku lewat `multiIf` |
| Payment `Credit Card`, `credit card `, `e-wallet` | `replaceRegexpAll` → `credit_card`, `e_wallet` |
| Timestamp `N/A` | baris ditolak (`parseDateTimeBestEffortOrZero`) |
| Quantity ≤ 0 | baris ditolak |
| `order_items` yatim (tanpa order induk) | lolos Silver, **dibuang di Gold** lewat `INNER JOIN` |

## Keputusan desain (bahan diskusi wawancara)

- **ELT, bukan ETL klasik.** Python hanya memuat file dan mengorkestrasi. Transformasi berjalan di ClickHouse sebagai SQL yang bisa di-review dan di-test.
- **Bronze serba `String`.** Tidak ada load yang gagal karena tipe data, dan data asli selalu bisa di-replay. `_batch_id` memberi lineage dan audit.
- **Idempotent.** `TRUNCATE + INSERT SELECT` di Silver dan Gold membuat pipeline aman dijalankan ulang tanpa duplikasi.
- **Desain tabel ClickHouse.** `ORDER BY` dipilih sesuai pola filter (tanggal dulu), `PARTITION BY toYYYYMM` untuk tabel besar, `LowCardinality(String)` untuk kolom kategorikal, `Decimal` untuk uang (bukan `Float`).
- **Kontrak metrik tunggal.** Definisi "revenue" (`status = 'completed'`) hanya ada di layer mart, sehingga dashboard tidak menghitung ulang logika bisnis.
- **Reconciliation.** DQ mencocokkan total revenue `fact_sales` ↔ `mart_daily_sales` ↔ `mart_monthly_kpi`, jadi mart yang menyimpang langsung ketahuan.
- **Dashboard menampilkan sumber dengan jelas.** Spring Boot membaca metrik dari `gold.fact_sales` dan detail freshness/event dari metadata pipeline serta Bronze lewat `JdbcTemplate`; event CDC belum berarti metrik Gold sudah diproses ulang.

## Ide pengembangan

1. **Incremental load**: ganti full refresh dengan `INSERT` per `_batch_id` atau `ReplacingMergeTree` + `FINAL`.
2. **SCD Type 2** untuk `dim_customer` (riwayat perubahan kota) dengan `valid_from`, `valid_to`, `is_current`.
3. **Materialized View + `AggregatingMergeTree`** untuk mart real-time.
4. **dbt-clickhouse** menggantikan runner SQL (lineage graph, `dbt test`, dokumentasi otomatis).
5. **Airflow / Dagster** untuk penjadwalan harian, plus alert ke Slack saat DQ gagal.
6. **Incremental CDC ke Gold** agar metrik dashboard dapat menyegarkan diri setelah event Bronze diproses.
7. **CI/CD** (GitHub Actions): lint SQL (sqlfluff), `pytest`, build Maven, jalankan pipeline di service container ClickHouse.

## Tips memajang di portofolio

- Tambahkan screenshot dashboard dan diagram arsitektur di bagian atas README.
- Tulis dampak bisnis, misalnya *"Membangun pipeline medallion di ClickHouse dengan 12 automated DQ checks dan reconciliation revenue lintas layer; segmentasi RFM mengidentifikasi 322 Champions yang menyumbang ±39% revenue"* (sesuaikan angka dengan hasil run Anda).
- Siapkan jawaban untuk: *kenapa ClickHouse, kenapa Bronze serba String, bagaimana menangani data terlambat (late-arriving), bagaimana membuatnya incremental.*
