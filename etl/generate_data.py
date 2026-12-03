"""Generator data e-commerce sintetis (konteks Indonesia) lengkap dengan data kotor.

Data kotor yang sengaja disuntikkan (untuk didemokan di layer Silver):
  - baris duplikat, email huruf besar + spasi, kota kosong, variasi penulisan gender
  - variasi status & metode pembayaran, timestamp tidak valid ('N/A')
  - quantity <= 0 dan order_items yatim (order_id tidak ada)
"""
import argparse
import csv
import logging
import random
from bisect import bisect_right
from datetime import date, datetime, time, timedelta

from etl import config

log = logging.getLogger(__name__)

START, END = date(2025, 1, 1), date(2026, 11, 30)

FIRST = ["Budi", "Siti", "Agus", "Dewi", "Rina", "Andi", "Putri", "Eko", "Wulan", "Hendra", "Sari", "Dimas",
         "Ayu", "Rizky", "Fajar", "Nina", "Bayu", "Intan", "Yoga", "Maya", "Irfan", "Lestari", "Galih", "Citra"]
LAST = ["Santoso", "Wijaya", "Pratama", "Kusuma", "Hidayat", "Saputra", "Lestari", "Nugroho", "Rahayu",
        "Setiawan", "Permata", "Utama", "Firmansyah", "Anggraini", "Susanto", "Ramadhan"]
DOMAINS = ["gmail.com", "yahoo.co.id", "outlook.com", "mail.id"]

# (kota, provinsi, bobot populasi)
LOCATIONS = [
    ("Jakarta", "DKI Jakarta", 28), ("Bandung", "Jawa Barat", 10), ("Bekasi", "Jawa Barat", 8),
    ("Semarang", "Jawa Tengah", 6), ("Surabaya", "Jawa Timur", 12), ("Malang", "Jawa Timur", 4),
    ("Tangerang", "Banten", 8), ("Yogyakarta", "DI Yogyakarta", 5), ("Medan", "Sumatera Utara", 6),
    ("Makassar", "Sulawesi Selatan", 4), ("Denpasar", "Bali", 3), ("Palembang", "Sumatera Selatan", 3),
    ("Balikpapan", "Kalimantan Timur", 3),
]

# kategori -> (harga min, harga maks, merek, jenis produk)
CATEGORIES = {
    "Electronics": (500_000, 15_000_000, ["Samsung", "Xiaomi", "Asus", "Logitech", "Anker"],
                    ["Headphone", "Smartwatch", "Keyboard", "Power Bank", "Speaker", "Monitor"]),
    "Fashion": (80_000, 1_500_000, ["Uniqlo", "Erigo", "Eiger", "Cotton Ink", "Nike"],
                ["T-Shirt", "Jaket", "Sneakers", "Tas Ransel", "Celana Chino"]),
    "Home & Living": (50_000, 4_000_000, ["IKEA", "Informa", "Philips", "Miyako", "Lock&Lock"],
                      ["Rice Cooker", "Lampu LED", "Rak Buku", "Blender", "Set Panci"]),
    "Beauty": (30_000, 700_000, ["Wardah", "Somethinc", "Emina", "Skintific", "Azarine"],
               ["Serum", "Sunscreen", "Lip Tint", "Moisturizer", "Facial Wash"]),
    "Sports": (60_000, 3_000_000, ["Specs", "Adidas", "Decathlon", "Mizuno", "Yonex"],
               ["Raket", "Matras Yoga", "Sepatu Lari", "Dumbbell", "Botol Minum"]),
    "Books": (40_000, 300_000, ["Gramedia", "Bentang", "Mizan", "Elex Media"],
              ["Novel", "Buku Bisnis", "Komik", "Buku Anak", "Self-Improvement"]),
}

STATUS_VARIANTS = {
    "completed": ["completed", "Completed", "COMPLETED", "completed ", "complete", "done"],
    "cancelled": ["cancelled", "Cancelled", "canceled", "CANCELLED"],
    "returned": ["returned", "Returned", "return"],
    "pending": ["pending", "Pending", "PENDING"],
}
PAYMENT_VARIANTS = ["Credit Card", "credit card ", "Bank Transfer", "BANK TRANSFER", "E-Wallet", "e-wallet", "COD", "cod"]
PAYMENT_WEIGHTS = [20, 5, 18, 4, 30, 5, 14, 4]
GENDER_VARIANTS = {"Male": ["M", "male", "Pria", "Male"], "Female": ["F", "female", "Wanita", "Female"]}


def day_weight(d: date, progress: float) -> float:
    """Pola musiman: tren naik, weekend, tanggal gajian, dan promo tanggal kembar."""
    w = 1.0 + 0.6 * progress
    if d.weekday() >= 5:
        w *= 1.15
    if d.day >= 25 or d.day <= 1:
        w *= 1.25
    if (d.month, d.day) in {(9, 9), (10, 10), (11, 11), (12, 12)}:
        w *= 2.5
    return w


def gen_customers(n: int, rng: random.Random) -> list[dict]:
    first_signup, last_signup = date(2024, 6, 1), date(2026, 10, 31)
    span = (last_signup - first_signup).days
    weights = [loc[2] for loc in LOCATIONS]
    customers = []
    for _ in range(n):
        city, province, _w = rng.choices(LOCATIONS, weights=weights)[0]
        first, last = rng.choice(FIRST), rng.choice(LAST)
        customers.append({
            "name": f"{first} {last}",
            "email": f"{first}.{last}{rng.randint(1, 99)}@{rng.choice(DOMAINS)}".lower(),
            "city": city, "province": province,
            "signup": first_signup + timedelta(days=int(span * rng.random() ** 1.3)),
            "gender": rng.choice(["Male", "Female"]),
        })
    customers.sort(key=lambda c: c["signup"])
    for i, c in enumerate(customers, start=1):
        c["id"] = i
    return customers


def gen_products(n: int, rng: random.Random) -> list[dict]:
    products = []
    cats = list(CATEGORIES)
    for i in range(1, n + 1):
        cat = rng.choices(cats, weights=[20, 25, 18, 16, 12, 9])[0]
        lo, hi, brands, kinds = CATEGORIES[cat]
        brand, kind = rng.choice(brands), rng.choice(kinds)
        price = round(rng.uniform(lo, hi) / 1000) * 1000
        products.append({
            "id": i, "name": f"{brand} {kind} {rng.randint(100, 999)}", "category": cat, "brand": brand,
            "price": price, "cost": round(price * rng.uniform(0.55, 0.85)),
        })
    return products


def gen_orders(n_orders: int, customers: list[dict], products: list[dict], rng: random.Random):
    days = [START + timedelta(d) for d in range((END - START).days + 1)]
    weights = [day_weight(d, i / len(days)) for i, d in enumerate(days)]
    order_days = sorted(rng.choices(days, weights=weights, k=n_orders))
    signups = [c["signup"] for c in customers]
    popularity = [rng.paretovariate(1.3) for _ in products]

    orders, items, item_id = [], [], 1
    for order_id, d in enumerate(order_days, start=100001):
        eligible = bisect_right(signups, d)
        cust = customers[min(int(eligible * rng.random() ** 1.6), eligible - 1)]  # repeat buyer bias
        status = rng.choices(list(STATUS_VARIANTS), weights=[82, 8, 4, 6])[0]
        if status == "pending" and (END - d).days > 14:
            status = "completed"
        ts = datetime.combine(d, time(rng.randint(7, 23), rng.randint(0, 59), rng.randint(0, 59)))
        orders.append({"id": order_id, "customer": cust["id"], "ts": ts, "status": status,
                       "payment": rng.choices(PAYMENT_VARIANTS, weights=PAYMENT_WEIGHTS)[0]})

        promo = (d.month, d.day) in {(9, 9), (10, 10), (11, 11), (12, 12)}
        picked: set[int] = set()
        for _ in range(rng.choices([1, 2, 3, 4], weights=[55, 25, 15, 5])[0]):
            p = rng.choices(products, weights=popularity)[0]
            if p["id"] in picked:
                continue
            picked.add(p["id"])
            discount = rng.choice([10, 20, 30]) if promo else rng.choice([0, 0, 0, 0, 5, 10, 15])
            items.append({"id": item_id, "order": order_id, "product": p["id"],
                          "qty": rng.choices([1, 2, 3], weights=[80, 15, 5])[0],
                          "price": p["price"], "discount": discount})
            item_id += 1
    return orders, items


def write_csv(name: str, rows: list[list], dup_rate: float, rng: random.Random) -> int:
    header = config.SOURCE_TABLES[name]
    rows = rows + [list(r) for r in rng.sample(rows, int(len(rows) * dup_rate))]  # duplikat
    rng.shuffle(rows)
    path = config.RAW_DIR / f"{name}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(header)
        writer.writerows(rows)
    log.info("Ditulis %-12s %7d baris -> %s", name, len(rows), path.name)
    return len(rows)


def generate(n_customers=2000, n_products=150, n_orders=20000, seed=42) -> None:
    rng = random.Random(seed)
    config.RAW_DIR.mkdir(parents=True, exist_ok=True)
    customers = gen_customers(n_customers, rng)
    products = gen_products(n_products, rng)
    orders, items = gen_orders(n_orders, customers, products, rng)

    cust_rows = []
    for c in customers:
        email, city, name = c["email"], c["city"], c["name"]
        if rng.random() < 0.03:
            email = f"  {email.upper()} "
        if rng.random() < 0.04:
            city = ""
        if rng.random() < 0.15:
            name = name.upper()
        cust_rows.append([c["id"], name, email, city, c["province"], c["signup"].isoformat(),
                          rng.choice(GENDER_VARIANTS[c["gender"]])])

    prod_rows = [[p["id"], p["name"], p["category"], p["brand"], f'{p["price"]:.2f}', f'{p["cost"]:.2f}'] for p in products]

    order_rows = []
    for o in orders:
        ts = "N/A" if rng.random() < 0.003 else o["ts"].isoformat(sep=rng.choice(["T", " "]))
        order_rows.append([o["id"], o["customer"], ts, rng.choice(STATUS_VARIANTS[o["status"]]), o["payment"]])

    item_rows = []
    for it in items:
        qty = -1 if rng.random() < 0.004 else it["qty"]
        item_rows.append([it["id"], it["order"], it["product"], qty, f'{it["price"]:.2f}', it["discount"]])
    for k in range(15):  # order_items yatim
        item_rows.append([900000 + k, 990000 + k, rng.randint(1, n_products), 1, "100000.00", 0])

    write_csv("customers", cust_rows, 0.01, rng)
    write_csv("products", prod_rows, 0.0, rng)
    write_csv("orders", order_rows, 0.008, rng)
    write_csv("order_items", item_rows, 0.005, rng)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--customers", type=int, default=2000)
    parser.add_argument("--products", type=int, default=150)
    parser.add_argument("--orders", type=int, default=20000)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    generate(args.customers, args.products, args.orders, args.seed)


if __name__ == "__main__":
    main()
