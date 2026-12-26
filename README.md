# OpsPilot â€” AI-Powered IT Operations & Incident Response

**Domain:** Cloud-Native AIOps
**Platform:** Python, FastAPI, Docker, Kubernetes
**Project Status:** Core implementation completed; final validation and documentation in progress.

## 1. Project Overview

OpsPilot is an AI-powered IT Operations and Incident Response platform designed to monitor infrastructure, detect anomalies, correlate incidents, investigate root causes and recommend safe remediation strategies.

It follows a closed-loop AIOps approach:

**Detect â†’ Diagnose â†’ Decide â†’ Remediate â†’ Verify â†’ Learn**

The platform combines traditional infrastructure monitoring, machine learning, Large Language Models (LLMs), Retrieval-Augmented Generation (RAG) and risk-aware automation to improve incident response.

## 2. Key Features

### Infrastructure Monitoring
- Real-time CPU, RAM and disk monitoring.
- Configurable warning and critical thresholds.
- Continuous resource monitoring.
- Kubernetes cluster monitoring.

### Intelligent Incident Management
- Automated alert generation.
- Duplicate alert prevention.
- Incident correlation within a five-minute window.
- Severity escalation.
- Incident lifecycle management.
- Alert recovery tracking.

### AI-Based Anomaly Detection
- Machine learning using Isolation Forest.
- Detection of unusual system resource patterns.
- Anomaly scoring and alert generation.

### AI-Powered Root Cause Analysis
- Local LLM integration using Ollama and Qwen 2.5.
- Retrieval-Augmented Generation (RAG).
- Evidence-based incident investigation.
- Confidence assessment and explicit identification of missing evidence.
- Separation of AI-generated hypotheses from verified findings.

### Risk-Aware Remediation
- Risk Policy Engine.
- Automatic execution eligibility for low-risk actions.
- Human approval for high-risk actions.
- Blocking of disabled or prohibited actions.
- Recovery verification before incident resolution.

### Observability
- Prometheus metrics collection.
- Grafana monitoring dashboards.
- OpenTelemetry distributed tracing.
- Jaeger trace visualization.
- Structured application logging.

### Cloud and Container Integration
- Docker-based deployment.
- Kubernetes monitoring.
- AWS integration for infrastructure information.
- Local development without requiring paid cloud monitoring services.

## 3. Architecture

```text
Infrastructure
      |
      v
Metrics, Logs, Events and Traces
      |
      v
Prometheus + System Monitoring
      |
      v
Anomaly Detection (Isolation Forest)
      |
      v
Alert Generation and Correlation
      |
      v
FastAPI Backend
      |
      v
AI Root Cause Analysis
(Ollama + RAG)
      |
      v
Risk Policy Engine
      |
      v
+---------------------------+
| Auto Execute              |
| Human Approval            |
| Block Action              |
+---------------------------+
      |
      v
Remediation and Recovery Verification
      |
      v
Incident Resolution
```

**Observability:** Prometheus, Grafana, OpenTelemetry and Jaeger provide monitoring and tracing capabilities across the platform.

## 4. Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python |
| Backend | FastAPI |
| System Monitoring | psutil |
| Database | SQLite, SQLAlchemy |
| Machine Learning | Scikit-learn, Isolation Forest |
| AI / LLM | Ollama, Qwen 2.5 |
| RAG | TF-IDF-based retrieval |
| Monitoring | Prometheus |
| Visualization | Grafana |
| Distributed Tracing | OpenTelemetry, Jaeger |
| Containers | Docker, Docker Compose |
| Orchestration | Kubernetes |
| Cloud | AWS |
| Testing | Pytest |
| Development | VS Code, Git |

## 5. Project Configuration

Default resource thresholds:

| Resource | Warning | Critical |
|---|---:|---:|
| CPU Usage | 70% | 85% |
| RAM Usage | 75% | 90% |
| Disk Usage | 80% | 90% |

The monitoring interval is configurable through the project configuration.

## 6. Running the Project

### Prerequisites
- Python
- Docker Desktop
- Docker Compose
- Git

### Step 1: Clone the repository

```bash
git clone <your-repository-url>
cd <repository-folder>
```

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 3: Install dependencies

```bash
python -m pip install -r requirements.txt
```

### Step 4: Start the application

Start the Docker-based services:

```bash
docker compose up -d --build
```

### Step 5: Verify the backend

```bash
curl http://localhost:8000/health
```

API documentation:

http://localhost:8000/docs

## 7. Monitoring and Observability

| Service | Local URL |
|---|---|
| FastAPI | http://localhost:8000 |
| API Documentation | http://localhost:8000/docs |
| Prometheus Metrics | http://localhost:8000/prometheus |
| Prometheus UI | http://localhost:9090 |
| Grafana | http://localhost:3000 |
| Jaeger | http://localhost:16686 |

Grafana provides dashboards for:
- CPU, RAM and disk usage.
- Open, resolved and critical incidents.
- Active alerts.
- Machine learning anomaly scores.
- Kubernetes pod and deployment health.

Jaeger provides distributed trace visualization for instrumented backend operations.

## 8. Testing

Run the automated recovery verification tests:

```bash
python -m pytest tests -v
```

Current automated tests cover:
- Successful recovery verification.
- Unsuccessful recovery verification.
- Inconclusive recovery verification.
- Preventing incident resolution when alert recovery fails.

## 9. Safety and Reliability

OpsPilot follows a risk-aware remediation approach.

- Low-risk actions can qualify for automatic execution.
- High-risk actions require human approval.
- Critical or disabled actions are blocked.
- Destructive operations are not automatically executed.
- Incident resolution requires verified recovery conditions.

Global action execution is disabled by default in the current configuration.

## 10. Future Enhancements

Potential future improvements include:
- More comprehensive automated integration testing.
- Advanced multi-service root cause analysis.
- Improved dependency and service topology mapping.
- More extensive automated remediation workflows.
- Enhanced incident learning and knowledge-base updates.
- Production-grade authentication and authorization.
- Expanded cloud monitoring integrations.

## 11. Project Information

**Project Name:** OpsPilot
**Project Category:** AI-Powered IT Operations (AIOps)
**Architecture:** Cloud-Native and Kubernetes-Aware
**Primary Objective:** Intelligent incident detection, diagnosis and safe recovery.
