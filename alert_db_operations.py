
from database import SessionLocal
from models import Alert


def save_alert(alert_data):
    db = SessionLocal()

    try:
        existing_alert = db.query(Alert).filter(
            Alert.alert_id == alert_data["alert_id"]
        ).first()

        if existing_alert:
            existing_alert.current_value = alert_data["current_value"]
            existing_alert.severity = alert_data["severity"]
            existing_alert.message = alert_data["message"]
            existing_alert.timestamp = alert_data["timestamp"]
            existing_alert.is_test = alert_data.get("is_test", False)
            existing_alert.source = alert_data.get("source", "threshold")
            existing_alert.status = "ACTIVE"

            if alert_data.get("incident_id"):
                existing_alert.incident_id = alert_data["incident_id"]

        else:
            new_alert = Alert(
                alert_id=alert_data["alert_id"],
                resource=alert_data["resource"],
                current_value=alert_data["current_value"],
                severity=alert_data["severity"],
                message=alert_data["message"],
                timestamp=alert_data["timestamp"],
                status="ACTIVE",
                incident_id=alert_data.get("incident_id"),
                is_test=alert_data.get("is_test", False),
                source=alert_data.get("source", "threshold")
            )

            db.add(new_alert)

        db.commit()
        print("Alert database updated successfully!")

    except Exception as error:
        db.rollback()
        print(f"Alert database error: {error}")

    finally:
        db.close()


def recover_alert(resource, incident_id=None):
    """
    Recover the latest active alert for a resource.
    When incident_id is supplied, only recover an alert
    belonging to that incident.
    """

    db = SessionLocal()

    try:
        query = db.query(Alert).filter(
            Alert.resource == resource,
            Alert.status == "ACTIVE"
        )

        if incident_id:
            query = query.filter(
                Alert.incident_id == incident_id
            )

        active_alert = query.order_by(
            Alert.id.desc()
        ).first()

        if active_alert:
            active_alert.status = "RECOVERED"

            recovered_incident_id = active_alert.incident_id
            recovered_alert_id = active_alert.alert_id

            db.commit()

            print(f"Alert recovered: {resource}")

            return {
                "incident_id": recovered_incident_id,
                "alert_id": recovered_alert_id,
                "resource": resource
            }

        return None

    except Exception as error:
        db.rollback()
        print(f"Alert recovery database error: {error}")
        return None

    finally:
        db.close()
