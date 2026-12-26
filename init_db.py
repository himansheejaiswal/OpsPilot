
from sqlalchemy import inspect, text

from database import engine, Base
from models import (
    Metric,
    Alert,
    Incident,
    RCAResult,
    ApprovalRequest
)


# Create missing tables without deleting existing data.
Base.metadata.create_all(bind=engine)


def add_column_if_missing(table_name, column_name, column_definition):
    inspector = inspect(engine)

    existing_columns = [
        column["name"]
        for column in inspector.get_columns(table_name)
    ]

    if column_name not in existing_columns:
        with engine.begin() as connection:
            connection.execute(
                text(
                    f"ALTER TABLE {table_name} "
                    f"ADD COLUMN {column_name} {column_definition}"
                )
            )

        print(f"{table_name}.{column_name} added successfully!")
    else:
        print(f"{table_name}.{column_name} already exists!")


# Alert table migrations
add_column_if_missing(
    "alerts",
    "status",
    "VARCHAR NOT NULL DEFAULT 'ACTIVE'"
)

add_column_if_missing(
    "alerts",
    "incident_id",
    "VARCHAR"
)

add_column_if_missing(
    "alerts",
    "is_test",
    "BOOLEAN"
)

add_column_if_missing(
    "alerts",
    "source",
    "VARCHAR"
)

# RCA results migration
add_column_if_missing(
    "rca_results",
    "explainability",
    "TEXT"
)

# Incident classification migrations
add_column_if_missing(
    "incidents",
    "is_test",
    "BOOLEAN"
)

add_column_if_missing(
    "incidents",
    "source",
    "VARCHAR"
)

print("OpsPilot database initialization completed successfully!")
