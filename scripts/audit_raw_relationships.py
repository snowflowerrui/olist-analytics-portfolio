"""对 Task 03 的九份原始 CSV 执行只读关系验证，输出 JSON。"""
import csv
import hashlib
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from itertools import product
from pathlib import Path

KEYS = {
    "orders": [("order_id",)],
    "customers": [("customer_id",), ("customer_unique_id",)],
    "order_items": [("order_id",), ("order_item_id",), ("order_id", "order_item_id")],
    "order_payments": [("order_id",), ("payment_sequential",), ("order_id", "payment_sequential")],
    "order_reviews": [("review_id",), ("order_id",), ("order_id", "review_id"),
                      ("order_id", "review_id", "review_creation_date", "review_answer_timestamp")],
    "products": [("product_id",)],
    "sellers": [("seller_id",)],
    "category_translation": [("product_category_name",)],
    "geolocation": [("geolocation_zip_code_prefix",),
                    ("geolocation_zip_code_prefix", "geolocation_city", "geolocation_state"),
                    ("geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"),
                    ("geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng",
                     "geolocation_city", "geolocation_state")],
}
RELATIONS = [
    ("orders", "customer_id", "customers", "customer_id"),
    ("orders", "order_id", "order_items", "order_id"),
    ("orders", "order_id", "order_payments", "order_id"),
    ("orders", "order_id", "order_reviews", "order_id"),
    ("order_items", "product_id", "products", "product_id"),
    ("order_items", "seller_id", "sellers", "seller_id"),
    ("products", "product_category_name", "category_translation", "product_category_name"),
    ("customers", "customer_zip_code_prefix", "geolocation", "geolocation_zip_code_prefix"),
    ("sellers", "seller_zip_code_prefix", "geolocation", "geolocation_zip_code_prefix"),
]


def profile_keys(rows, specs):
    """完全重复以全部解析字段比较，候选键重复以指定字段比较。"""
    unique_rows = set()
    duplicates = 0
    counts = [Counter() for _ in specs]
    missing = [0] * len(specs)
    for row in rows:
        raw = tuple(row.values())
        duplicates += raw in unique_rows
        unique_rows.add(raw)
        for i, fields in enumerate(specs):
            key = tuple(row[field] for field in fields)
            if all(value.strip() for value in key):
                counts[i][key] += 1
            else:
                missing[i] += 1
    return duplicates, [
        dict(fields=fields, missing=absent, distinct=len(counter),
             repeated=sum(n > 1 for n in counter.values()),
             extra=sum(counter.values()) - len(counter))
        for fields, absent, counter in zip(specs, missing, counts)
    ]


def read_table(root, table):
    """按 CSV 记录读取，保留大小写、前导零和非空原始文本。"""
    name = ("product_category_name_translation.csv" if table == "category_translation"
            else f"olist_{table}_dataset.csv")
    with (root / name).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        for row in reader:
            if None in row or any(value is None for value in row.values()):
                raise ValueError(f"{name} 第 {reader.line_num} 行字段数异常")
            yield row


def direction(source, target):
    """按源记录统计匹配条数，空键按未匹配处理。"""
    bins = [0, 0, 0]
    maximum = joined = 0
    unmatched_keys = 0
    for key, count in source.items():
        matches = target.get(key, 0) if key.strip() else 0
        bins[min(matches, 2)] += count
        unmatched_keys += bool(key.strip()) and matches == 0
        maximum = max(maximum, matches)
        joined += count * matches
    return dict(bins=bins, max=maximum, keys=unmatched_keys, join=joined,
                missing=sum(n for k, n in source.items() if not k.strip()))


def identity(rows):
    forward, reverse = defaultdict(set), defaultdict(set)
    missing = 0
    for row in rows:
        local, person = row["customer_id"], row["customer_unique_id"]
        if local.strip() and person.strip():
            forward[local].add(person)
            reverse[person].add(local)
        else:
            missing += 1
    return dict(forward=Counter(map(len, forward.values())),
                reverse=Counter(map(len, reverse.values())), missing=missing)


def geography(geo_rows, tables):
    cities, states, pairs = defaultdict(set), defaultdict(set), defaultdict(set)
    frequency = Counter()
    for row in geo_rows:
        zip_code = row["geolocation_zip_code_prefix"]
        city, state = row["geolocation_city"], row["geolocation_state"]
        frequency[zip_code] += 1
        cities[zip_code].add(city)
        states[zip_code].add(state)
        pairs[zip_code].add((city, state))
    output = dict(frequency=Counter(frequency.values()),
                  multiple_cities=sum(len(x) > 1 for x in cities.values()),
                  multiple_states=sum(len(x) > 1 for x in states.values()))
    for table, prefix in [("customers", "customer"), ("sellers", "seller")]:
        counts = Counter(dict.fromkeys(("total", "zip", "city", "state", "pair"), 0))
        for row in tables[table]:
            key = row[f"{prefix}_zip_code_prefix"]
            city, state = row[f"{prefix}_city"], row[f"{prefix}_state"]
            counts["total"] += 1
            counts["zip"] += key in frequency
            counts["city"] += city in cities.get(key, ())
            counts["state"] += state in states.get(key, ())
            counts["pair"] += (city, state) in pairs.get(key, ())
        output[table] = counts
    return output


def join_example(tables):
    grouped = []
    for table in ("order_items", "order_payments", "order_reviews"):
        by_order = defaultdict(list)
        for row in tables[table]:
            by_order[row["order_id"]].append(row)
        grouped.append(by_order)
    items, payments, reviews = grouped
    # 选择三个环节均有多条记录且商品来自多个商家的最小教学样例。
    ideas = ((len(items[k]) * len(payments[k]) * len(reviews[k]), k)
             for k in items if min(len(items[k]), len(payments[k]), len(reviews[k])) >= 2
             and len({row["seller_id"] for row in items[k]}) > 1)
    predicted, key = min(ideas)
    order_rows = [row for row in tables["orders"] if row["order_id"] == key]
    joined = list(product(order_rows, items[key], payments[key], reviews[key]))
    assert predicted * len(order_rows) == len(joined)
    return dict(id=hashlib.sha256(key.encode()).hexdigest()[:12], orders=len(order_rows),
                items=len(items[key]), payments=len(payments[key]), reviews=len(reviews[key]),
                sellers=len({row["seller_id"] for row in items[key]}),
                predicted=predicted * len(order_rows), actual=len(joined),
                item_before=str(sum(Decimal(row["price"]) for row in items[key])),
                payment_before=str(sum(Decimal(row["payment_value"]) for row in payments[key])),
                item_after=str(sum(Decimal(row[1]["price"]) for row in joined)),
                payment_after=str(sum(Decimal(row[2]["payment_value"]) for row in joined)))


def audit(root):
    files = sorted(root.glob("*.csv"))
    assert len(files) == len(KEYS)
    hashes = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    tables = {table: list(read_table(root, table)) for table in KEYS if table != "geolocation"}
    geo = geography(read_table(root, "geolocation"), tables)
    profiles = {}
    indices = {(table, col): Counter(row[col] for row in tables[table])
               for a, ka, b, kb in RELATIONS for table, col in ((a, ka), (b, kb))
               if table != "geolocation"}
    indices["geolocation", "geolocation_zip_code_prefix"] = Counter(
        row["geolocation_zip_code_prefix"] for row in read_table(root, "geolocation"))
    for table, specs in KEYS.items():
        is_geo = table == "geolocation"
        count = sum(indices["geolocation", "geolocation_zip_code_prefix"].values()) if is_geo else len(tables[table])
        duplicates, keys = profile_keys(read_table(root, table) if is_geo else tables[table], specs)
        profiles[table] = dict(rows=count, duplicates=duplicates, keys=keys)
    links = []
    for a, ka, b, kb in RELATIONS:
        left, right = indices[a, ka], indices[b, kb]
        forward, reverse = direction(left, right), direction(right, left)
        assert forward["join"] == reverse["join"]
        links.append(dict(a=a, ka=ka, b=b, kb=kb, forward=forward, reverse=reverse,
                          unique_a=max(left.values()) == 1, unique_b=max(right.values()) == 1))
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == hashes[p.name] for p in files)
    return dict(hashes=hashes, profiles=profiles, links=links, identity=identity(tables["customers"]),
                geography=geo, example=join_example(tables))


if __name__ == "__main__":
    print(json.dumps(audit(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("data/raw")),
                     ensure_ascii=False, indent=2))
