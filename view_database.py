
from database import SessionLocal
from models import Metric

db = SessionLocal()

try:
    records = db.query(Metric).all()

    print("\nOPS PILOT DATABASE RECORDS")
    print("==========================")

    for record in records:
        print(f"ID: {record.id}")
        print(f"Timestamp: {record.timestamp}")
        print(f"CPU: {record.cpu_usage}%")
        print(f"RAM: {record.ram_usage}%")
        print(f"Disk: {record.disk_usage}%")
        print("--------------------------")

    print(f"Total records: {len(records)}")

finally:
    db.close()
