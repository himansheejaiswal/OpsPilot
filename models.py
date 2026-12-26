
from sqlalchemy import Column, Integer, Float, String, Text, Boolean, text

from database import Base


# Metrics Database Table
class Metric(Base):
    __tablename__ = "metrics"

    id = Column(Integer, primary_key=True, index=True)
    timestamp = Column(String, nullable=False)
    cpu_usage = Column(Float, nullable=False)
    ram_usage = Column(Float, nullable=False)
    disk_usage = Column(Float, nullable=False)


# Incidents Database Table
class Incident(Base):
    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(String, nullable=False, unique=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=False)

    status = Column(
        String,
        nullable=False,
        default="OPEN",
        server_default=text("'OPEN'")
    )

    severity = Column(String, nullable=False)
    primary_resource = Column(String, nullable=False)
    first_seen = Column(String, nullable=False)
    last_seen = Column(String, nullable=False)

    event_count = Column(
        Integer,
        nullable=False,
        default=0,
        server_default=text("0")
    )

    is_test = Column(Boolean, nullable=True)
    source = Column(String, nullable=True)


# Alerts Database Table
class Alert(Base):
    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String, nullable=False)
    resource = Column(String, nullable=False)
    current_value = Column(Float, nullable=False)
    severity = Column(String, nullable=False)
    message = Column(String, nullable=False)
    timestamp = Column(String, nullable=False)

    status = Column(
        String,
        nullable=False,
        default="ACTIVE",
        server_default=text("'ACTIVE'")
    )

    incident_id = Column(String, nullable=True)
    is_test = Column(Boolean, nullable=True)
    source = Column(String, nullable=True)

# RCA Results Database Table
class RCAResult(Base):
    __tablename__ = "rca_results"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(String, nullable=False, index=True)
    analysis_engine = Column(String, nullable=False)
    rca_analysis = Column(Text, nullable=False)
    python_validation = Column(Text, nullable=False)
    evidence_counts = Column(Text, nullable=False)

    # Explainable AI data: evidence references,
    # contradictions, missing evidence and confidence reasons.
    # Nullable to preserve older RCA records.
    explainability = Column(Text, nullable=True)

    created_at = Column(String, nullable=False)



# ==========================================
# PHASE 16 - HUMAN APPROVAL REQUESTS
# ==========================================

class ApprovalRequest(Base):
    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)

    incident_id = Column(String, nullable=False, index=True)
    action_id = Column(String, nullable=False)
    environment = Column(String, nullable=False)
    risk_level = Column(String, nullable=False)

    status = Column(
        String,
        nullable=False,
        default="PENDING",
        server_default=text("'PENDING'")
    )

    requested_at = Column(String, nullable=False)

    reviewed_at = Column(String, nullable=True)
    reviewer = Column(String, nullable=True)
    review_reason = Column(Text, nullable=True)
