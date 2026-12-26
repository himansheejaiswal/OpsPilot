
from database import SessionLocal
from models import Metric

db = SessionLocal()

try:
    total = db.query(Metric).count()

    print("\n===== OpsPilot ML Data Check =====")
    print(f"Total metric records: {total}")

    if total > 0:
        latest = (
            db.query(Metric)
            .order_by(Metric.id.desc())
            .limit(5)
            .all()
        )

        print("\nLatest 5 records:")

        for metric in reversed(latest):
            print({
                "timestamp": metric.timestamp,
                "cpu": metric.cpu_usage,
                "ram": metric.ram_usage,
                "disk": metric.disk_usage
            })

finally:
    db.close()
