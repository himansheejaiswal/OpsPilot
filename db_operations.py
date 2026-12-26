
from database import SessionLocal
from models import Metric


def save_metric(metrics):

    # Open a database session
    db = SessionLocal()

    try:

        # Create a new metric record
        new_metric = Metric(
            timestamp=metrics["timestamp"],
            cpu_usage=metrics["cpu_usage"],
            ram_usage=metrics["ram_usage"],
            disk_usage=metrics["disk_usage"]
        )

        # Add record to database
        db.add(new_metric)

        # Save changes permanently
        db.commit()

        print("Metrics saved to database!")

    except Exception as error:

        db.rollback()
        print(f"Database error: {error}")

    finally:

        # Close database connection
        db.close()
