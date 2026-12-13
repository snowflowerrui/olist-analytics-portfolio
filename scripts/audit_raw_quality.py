"""从九份已验收 CSV 计算质量诊断。所有金额仅用于质量影响。"""
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

from audit_raw_relationships import audit, read_table

ROOT = Path(__file__).resolve().parents[1] / "data" / "raw"
FORMAT = "%Y-%m-%d %H:%M:%S"
MONEY = re.compile(r"[+-]?\d{1,10}(?:\.\d{1,2})?", re.ASCII)
DATE_FIELDS = ("order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
               "order_delivered_customer_date", "order_estimated_delivery_date")
PAIRS = ((0, 1, "下单→批准", 7), (1, 2, "批准→交运", 30),
         (2, 3, "交运→送达", 60), (0, 3, "下单→送达", 90),
         (0, 4, "下单→预计送达", 90), (0, 2, "下单→交运", 30),
         (1, 3, "批准→送达", 90))


def parse_date(value):
    if not value.strip():
        return None, "缺失"
    try:
        parsed = datetime.strptime(value, FORMAT)
        if parsed.strftime(FORMAT) == value:
            return parsed, "有效"
    except ValueError:
        pass
    return None, "格式或历法异常"


def zero_counts(row, fields, metrics):
    amounts = []
    for field in fields:
        value = row[field]
        counter = metrics[field]
        counter["总行"] += 1
        if not MONEY.fullmatch(value):
            counter["非法"] += 1
            raise ValueError(f"{field} 发现非法金额，停止金额汇总")
        exact = Decimal(value)
        counter["零值"] += exact == 0
        counter["负值"] += exact < 0
        counter["大于1000"] += exact > 1000
        counter["合计"] += exact
        counter["最小"] = min(counter.get("最小", exact), exact)
        counter["最大"] = max(counter.get("最大", exact), exact)
        amounts.append(exact)
    return amounts


def main():
    relationship = audit(ROOT)
    orders = {r["order_id"]: r for r in read_table(ROOT, "orders")}
    people = {r["customer_id"]: r["customer_unique_id"] for r in read_table(ROOT, "customers")}
    products = {r["product_id"]: r["product_category_name"] for r in read_table(ROOT, "products")}
    translation = {r["product_category_name"] for r in read_table(ROOT, "category_translation")}
    items, payments, reviews = defaultdict(Counter), defaultdict(Counter), Counter()
    sellers = defaultdict(set)
    money = defaultdict(Counter)
    groups = defaultdict(Counter)
    impacted = defaultdict(set)
    date_fields = defaultdict(Counter)
    date_by_status = defaultdict(Counter)
    intervals = defaultdict(Counter)
    time_extremes = {}
    monthly, daily = defaultdict(Counter), defaultdict(Counter)
    for key, order in orders.items():
        status = order["order_status"]
        parsed = []
        for field in DATE_FIELDS:
            dt, label = parse_date(order[field])
            parsed.append(dt)
            date_fields[field][label] += 1
            date_by_status[status][field + "：" + label] += 1
            if label != "有效":
                impacted[field + "：" + label].add(key)
        if parsed[0] is not None:
            day = parsed[0].date().isoformat()
            monthly[day[:7]][status] += 1
            daily[day][status] += 1
        for left, right, label, cutoff in PAIRS:
            if parsed[left] is None or parsed[right] is None:
                continue
            seconds = int((parsed[right] - parsed[left]).total_seconds())
            intervals[label]["可比较"] += 1
            for condition, suffix in ((seconds < 0, "负间隔"),
                                      (seconds > cutoff * 86400, f"超过{cutoff}日")):
                if condition:
                    intervals[label][suffix] += 1
                    impacted[label + "：" + suffix].add(key)
            old = time_extremes.get(label, (seconds, seconds))
            time_extremes[label] = (min(old[0], seconds), max(old[1], seconds))
    last = max(daily)
    category = defaultdict(Counter)
    category_sellers = defaultdict(set)
    ship = Counter()
    for item in read_table(ROOT, "order_items"):
        key = item["order_id"]
        price, freight = zero_counts(item, ("price", "freight_value"), money)
        items[key].update({"行数": 1, "商品": price, "运费": freight})
        if price > 1000:
            impacted["商品价格高于1000"].add(key)
        if freight == 0:
            impacted["零运费"].add(key)
        sellers[key].add(item["seller_id"])
        cat = products.get(item["product_id"], "")
        kind = "原品类缺失" if not cat.strip() else ("未翻译" if cat not in translation else "已翻译")
        category[kind].update({"明细": 1, "涉事明细商品金额": price})
        impacted[kind].add(key)
        category_sellers[kind].add(item["seller_id"])
        ship_dt, label = parse_date(item["shipping_limit_date"])
        ship[label] += 1
        if ship_dt and ship_dt.date().isoformat() > last:
            ship["晚于最后下单日"] += 1
            impacted["截止晚于最后下单日"].add(key)
        if ship_dt and ship_dt.year > 2018:
            ship["2018年后"] += 1
            impacted["截止超出2018年"].add(key)
    for row in read_table(ROOT, "order_payments"):
        payment, = zero_counts(row, ("payment_value",), money)
        payments[row["order_id"]].update({"行数": 1, "支付": payment})
        if payment > 1000:
            impacted["支付记录高于1000"].add(row["order_id"])
        if payment == 0:
            impacted["零支付记录"].add(row["order_id"])
    for row in read_table(ROOT, "order_reviews"):
        reviews[row["order_id"]] += 1
    status_counts = defaultdict(Counter)
    observed_amount = sum(t["商品"] for t in items.values())
    status_by_recon = defaultdict(Counter)
    recon = defaultdict(Counter)
    for key, order in orders.items():
        status = order["order_status"]
        has_items, has_payments, has_reviews = key in items, key in payments, key in reviews
        status_counts[status]["全状态分母"] += 1
        for flag, label in ((has_items, "无商品明细"), (has_payments, "无支付"), (has_reviews, "无评价")):
            if not flag:
                status_counts[status][label] += 1
                impacted[label].add(key)
        if reviews[key] > 1:
            impacted["多评价订单"].add(key)
        match = "双方存在"
        delta = None
        if not has_items:
            match = "双方缺失" if not has_payments else "仅缺商品明细"
        elif not has_payments:
            match = "仅缺支付"
        else:
            delta = payments[key]["支付"] - items[key]["商品"] - items[key]["运费"]
            match = "金额相等" if delta == 0 else ("支付较高" if delta > 0 else "支付较低")
        status_by_recon[match][status] += 1
        impacted[match].add(key)
        recon[match]["订单"] += 1
        if delta is not None:
            recon[match]["双方存在差额"] += delta
        # 零仅为分组金额加总占位，是否缺行独立报告。
        base = items.get(key, Counter())
        pay = payments.get(key, Counter())
        recon[match].update({"可观测商品": base["商品"], "可观测运费": base["运费"],
                             "可观测支付": pay["支付"]})
    # 分别测量评价事件，保留原始评价粒度。
    review_dates = defaultdict(Counter)
    for row in read_table(ROOT, "order_reviews"):
        key = row["order_id"]
        creation, first_state = parse_date(row["review_creation_date"])
        answer, second_state = parse_date(row["review_answer_timestamp"])
        review_dates["创建"][first_state] += 1
        review_dates["作答"][second_state] += 1
        if creation and answer:
            review_dates["作答间隔"]["可比较"] += 1
            days = (answer - creation).total_seconds() / 86400
            if days < 0 or days > 30:
                label = "负间隔" if days < 0 else "超过30日"
                review_dates["作答间隔"][label] += 1
                impacted["评价作答：" + label].add(key)

    impact = {}
    for label, keys in impacted.items():
        amount = sum((items[k]["商品"] for k in keys if k in items), Decimal(0))
        impact[label] = {
            "订单": len(keys), "消费者": len({people[orders[k]["customer_id"]] for k in keys}),
            "可归属商家": len({seller for k in keys for seller in sellers.get(k, ())}),
            "有商品明细订单": sum(k in items for k in keys),
            "订单整体可观测商品金额": amount,
            "金额占比": float(amount / observed_amount * 100),
            "状态": Counter(orders[k]["order_status"] for k in keys),
        }
    from calendar import monthrange
    coverage = {}
    for month, counts in sorted(monthly.items()):
        year, month_no = map(int, month.split("-"))
        dates = [f"{month}-{n:02d}" for n in range(1, monthrange(year, month_no)[1] + 1)]
        observed = [key for key in dates if key in daily]
        coverage[month] = {"状态": counts, "观测天数": len(observed), "日历天数": len(dates),
                           "无记录日期": [key for key in dates if key not in daily],
                           "最少观测日订单": min(sum(daily[key].values()) for key in observed)}
    end_diff = sum(r["可观测支付"] - r["可观测商品"] - r["可观测运费"] for r in recon.values())
    assert end_diff == Decimal("165318.88")
    assert all(hashlib.sha256(p.read_bytes()).hexdigest() == relationship["hashes"][p.name]
               for p in ROOT.glob("*.csv"))
    result = dict(phase01_recheck=relationship, money=money, breakdown=recon,
                  breakdown_by_status=status_by_recon, category=category,
                  category_distinct_sellers={k:len(v) for k,v in category_sellers.items()},
                  shipping=ship, status=status_counts, dates=date_fields,
                  dates_by_status=date_by_status, time_intervals=intervals,
                  time_interval_extremes_seconds=time_extremes, monthly=coverage, daily=daily,
                  impact=impact, review_dates=review_dates)
    print(json.dumps(result, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
