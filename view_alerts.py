from database import SessionLocal
from models import Alert

db = SessionLocal()

try:
    records = db.query(Alert).all()

    print("\nOPS PILOT ALERT HISTORY")
    print("=======================")

    for alert in records:
        print(f"Alert ID: {alert.alert_id}")
        print(f"Resource: {alert.resource}")
        print(f"Severity: {alert.severity}")
        print(f"Message: {alert.message}")
        print(f"Timestamp: {alert.timestamp}")
        print(f"Status: {alert.status}")
        print("-----------------------")

    print(f"Total alerts: {len(records)}")

finally:
    db.close()