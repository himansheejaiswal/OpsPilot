
const API = "http://127.0.0.1:8000";

let selectedIncidentId = null;
let rcaRequestInProgress = false;


// ==========================================
// COMMON HELPERS
// ==========================================

function createElement(tag, text, className) {
    const element = document.createElement(tag);

    if (text !== undefined && text !== null) {
        element.textContent = String(text);
    }

    if (className) {
        element.className = className;
    }

    return element;
}

function formatTimestamp(value) {
    if (!value) return "Unavailable";

    const date = new Date(value);

    return Number.isNaN(date.getTime())
        ? value
        : date.toLocaleString();
}

function addTextItem(parent, text, className = "") {
    const item = createElement("p", text, className);
    parent.appendChild(item);
    return item;
}

function createCard(title, className = "") {
    const card = createElement(
        "div",
        undefined,
        `card ${className}`.trim()
    );

    card.appendChild(createElement("h4", title));

    return card;
}

function addEmptyMessage(parent, message) {
    parent.appendChild(createElement("p", message, "empty-message"));
}

function getArray(value) {
    return Array.isArray(value) ? value : [];
}


// ==========================================
// 1. LOAD SYSTEM METRICS
// ==========================================

async function loadMetrics() {
    try {
        const response = await fetch(`${API}/metrics`);

        if (!response.ok) {
            throw new Error("Unable to load metrics");
        }

        const metrics = await response.json();

        document.getElementById("cpu").textContent =
            metrics.cpu_usage + "%";

        document.getElementById("ram").textContent =
            metrics.ram_usage + "%";

        document.getElementById("disk").textContent =
            metrics.disk_usage + "%";

        document.getElementById("cpu-bar").style.width =
            metrics.cpu_usage + "%";

        document.getElementById("ram-bar").style.width =
            metrics.ram_usage + "%";

        document.getElementById("disk-bar").style.width =
            metrics.disk_usage + "%";

        const statusResponse = await fetch(`${API}/status`);

        if (!statusResponse.ok) {
            throw new Error("Unable to load system status");
        }

        const statusData = await statusResponse.json();

        document.getElementById("status").textContent =
            statusData.system_status;

    } catch (error) {
        console.error("Metrics error:", error);
    }
}


// ==========================================
// 2. LOAD ACTIVE ALERTS
// ==========================================

async function loadActiveAlerts() {
    try {
        const response = await fetch(`${API}/alerts`);

        if (!response.ok) {
            throw new Error("Unable to load alerts");
        }

        const data = await response.json();
        const alertList = document.getElementById("alert-list");

        const alerts = Array.isArray(data.active_alerts)
            ? data.active_alerts
            : Object.values(data.active_alerts || {});

        alertList.innerHTML = "";

        if (alerts.length === 0) {
            alertList.textContent = "No active alerts.";
            return;
        }

        alerts.forEach(alert => {
            const item = createElement(
                "div",
                undefined,
                String(alert.severity || "warning").toLowerCase()
            );

            item.textContent =
                `${alert.severity} - ${alert.resource}: ${alert.message}`;

            alertList.appendChild(item);
        });

    } catch (error) {
        console.error("Active alerts error:", error);

        document.getElementById("alert-list").textContent =
            "Unable to load active alerts.";
    }
}


// ==========================================
// 3. LOAD ALERT HISTORY
// ==========================================

async function loadAlertHistory() {
    try {
        const response = await fetch(`${API}/alert-history`);

        if (!response.ok) {
            throw new Error("Unable to load alert history");
        }

        const data = await response.json();
        const historyList = document.getElementById("history-list");
        const history = data.alert_history || [];

        historyList.innerHTML = "";

        if (history.length === 0) {
            historyList.textContent = "No alert history available.";
            return;
        }

        history.forEach(alert => {
            const item = createElement(
                "div",
                undefined,
                String(alert.severity || "warning").toLowerCase()
            );

            item.textContent =
                `${alert.severity} - ${alert.resource}: ${alert.message} | Status: ${alert.status}`;

            historyList.appendChild(item);
        });

    } catch (error) {
        console.error("Alert history error:", error);

        document.getElementById("history-list").textContent =
            "Unable to load history.";
    }
}


// ==========================================
// 4. CHECK BACKEND CONNECTION
// ==========================================

async function checkBackendConnection() {
    const connection = document.getElementById("connection");

    try {
        const response = await fetch(`${API}/health`);

        if (!response.ok) {
            throw new Error("Backend unavailable");
        }

        connection.textContent = "● Backend Connected";
        connection.style.color = "#22c55e";

    } catch (error) {
        connection.textContent = "● Backend Disconnected";
        connection.style.color = "#ef4444";
    }
}


// ==========================================
// 5. LOAD AWS CONNECTION STATUS
// ==========================================

async function loadAWSStatus() {
    const connection = document.getElementById("aws-connection");
    const region = document.getElementById("aws-region");

    try {
        const response = await fetch(`${API}/aws/status`);

        if (!response.ok) {
            throw new Error("AWS connection failed");
        }

        const data = await response.json();

        if (!data.connected) {
            throw new Error(data.error || "AWS is disconnected");
        }

        connection.textContent = "● Connected";
        connection.style.color = "#22c55e";

        region.textContent = data.region || "Unknown";

    } catch (error) {
        console.error("AWS status error:", error);

        connection.textContent = "● Disconnected";
        connection.style.color = "#ef4444";

        region.textContent = "Unavailable";
    }
}


// ==========================================
// 6. LOAD AWS EC2 INSTANCES
// ==========================================

async function loadEC2Instances() {
    const countElement = document.getElementById("ec2-count");
    const listElement = document.getElementById("ec2-list");
    const updatedElement = document.getElementById("aws-updated");

    try {
        const response = await fetch(`${API}/aws/ec2/instances`);

        if (!response.ok) {
            throw new Error("Unable to retrieve EC2 instances");
        }

        const data = await response.json();

        if (!data.success) {
            throw new Error(data.error || "EC2 monitoring failed");
        }

        const instances = data.instances || [];

        countElement.textContent = data.count ?? instances.length;
        listElement.innerHTML = "";

        if (instances.length === 0) {
            listElement.textContent =
                "No EC2 instances found in this region.";
        } else {
            instances.forEach(instance => {
                const item = createElement("div", undefined, "card");

                item.appendChild(
                    createElement("h4", instance.instance_id || "Unknown ID")
                );

                item.appendChild(
                    createElement(
                        "p",
                        `Type: ${instance.instance_type || "N/A"} | ` +
                        `State: ${instance.state || "N/A"} | ` +
                        `Availability Zone: ${instance.availability_zone || "N/A"}`
                    )
                );

                item.appendChild(
                    createElement(
                        "p",
                        `Private IP: ${instance.private_ip || "N/A"} | ` +
                        `Public IP: ${instance.public_ip || "N/A"}`
                    )
                );

                listElement.appendChild(item);
            });
        }

        updatedElement.textContent =
            "AWS data last checked: " + new Date().toLocaleTimeString();

    } catch (error) {
        console.error("EC2 monitoring error:", error);

        countElement.textContent = "Unavailable";

        listElement.textContent =
            "Unable to retrieve EC2 instance information.";

        updatedElement.textContent = "AWS data unavailable.";
    }
}


// ==========================================
// 7. LOAD KUBERNETES MONITORING
// ==========================================

async function loadKubernetesMonitoring() {

    const elements = {
        connection: document.getElementById("k8s-connection"),
        namespaces: document.getElementById("k8s-namespaces"),
        nodes: document.getElementById("k8s-nodes"),
        pods: document.getElementById("k8s-pods"),
        deployments: document.getElementById("k8s-deployments"),
        restarts: document.getElementById("k8s-restarts"),
        nodeList: document.getElementById("k8s-node-list"),
        podList: document.getElementById("k8s-pod-list"),
        deploymentList: document.getElementById("k8s-deployment-list"),
        updated: document.getElementById("k8s-updated")
    };

    try {
        const responses = await Promise.all([
            fetch(`${API}/kubernetes/status`),
            fetch(`${API}/kubernetes/nodes`),
            fetch(`${API}/kubernetes/pods`),
            fetch(`${API}/kubernetes/deployments`)
        ]);

        if (!responses.every(response => response.ok)) {
            throw new Error("Unable to retrieve Kubernetes data");
        }

        const [status, nodesData, podsData, deploymentsData] =
            await Promise.all(responses.map(response => response.json()));

        if (!status.connected) {
            throw new Error(status.error || "Kubernetes disconnected");
        }

        if (
            !nodesData.success ||
            !podsData.success ||
            !deploymentsData.success
        ) {
            throw new Error("Kubernetes monitoring request failed");
        }

        elements.connection.textContent = "● Connected";
        elements.connection.style.color = "#22c55e";

        const nodes = nodesData.nodes || [];
        const pods = podsData.pods || [];
        const deployments = deploymentsData.deployments || [];

        const readyNodes =
            nodes.filter(node => node.status === "Ready").length;

        const runningPods =
            pods.filter(pod => pod.status === "Running").length;

        const totalRestarts = pods.reduce(
            (total, pod) => total + (pod.restart_count || 0),
            0
        );

        const readyDeployments = deployments.filter(
            deployment =>
                deployment.ready_replicas === deployment.desired_replicas
        ).length;

        elements.namespaces.textContent = status.namespace_count;
        elements.nodes.textContent = `${readyNodes}/${nodes.length} Ready`;
        elements.pods.textContent = `${runningPods}/${pods.length} Running`;

        elements.deployments.textContent =
            `${readyDeployments}/${deployments.length} Ready`;

        elements.restarts.textContent = totalRestarts;

        // Node details
        elements.nodeList.innerHTML = "";

        if (nodes.length === 0) {
            elements.nodeList.textContent = "No Kubernetes nodes found.";
        } else {
            nodes.forEach(node => {
                const item = createElement("div", undefined, "card");

                item.appendChild(createElement("h4", node.name));

                item.appendChild(
                    createElement(
                        "p",
                        `Status: ${node.status} | Version: ${node.kubernetes_version} | OS: ${node.os}`
                    )
                );

                elements.nodeList.appendChild(item);
            });
        }

        // Pod details
        elements.podList.innerHTML = "";

        if (pods.length === 0) {
            elements.podList.textContent = "No Kubernetes pods found.";
        } else {
            pods.forEach(pod => {
                const item = createElement("div", undefined, "card");

                item.appendChild(createElement("h4", pod.name));

                item.appendChild(
                    createElement(
                        "p",
                        `Namespace: ${pod.namespace} | Status: ${pod.status} | ` +
                        `Node: ${pod.node || "Unassigned"} | Restarts: ${pod.restart_count}`
                    )
                );

                elements.podList.appendChild(item);
            });
        }

        // Deployment details
        elements.deploymentList.innerHTML = "";

        if (deployments.length === 0) {
            elements.deploymentList.textContent =
                "No Kubernetes deployments found.";
        } else {
            deployments.forEach(deployment => {
                const item = createElement("div", undefined, "card");

                item.appendChild(createElement("h4", deployment.name));

                item.appendChild(
                    createElement(
                        "p",
                        `Namespace: ${deployment.namespace} | ` +
                        `Desired: ${deployment.desired_replicas} | ` +
                        `Ready: ${deployment.ready_replicas} | ` +
                        `Available: ${deployment.available_replicas}`
                    )
                );

                elements.deploymentList.appendChild(item);
            });
        }

        elements.updated.textContent =
            "Kubernetes data last checked: " +
            new Date().toLocaleTimeString();

    } catch (error) {
        console.error("Kubernetes monitoring error:", error);

        elements.connection.textContent = "● Disconnected / Error";
        elements.connection.style.color = "#ef4444";

        elements.namespaces.textContent = "Unavailable";
        elements.nodes.textContent = "Unavailable";
        elements.pods.textContent = "Unavailable";
        elements.deployments.textContent = "Unavailable";
        elements.restarts.textContent = "Unavailable";

        elements.nodeList.textContent =
            "Unable to load node information.";

        elements.podList.textContent =
            "Unable to load pod information.";

        elements.deploymentList.textContent =
            "Unable to load deployment information.";

        elements.updated.textContent = "Kubernetes data unavailable.";
    }
}


// ==========================================
// 8. LOAD INCIDENT MANAGEMENT
// ==========================================

async function loadIncidentManagement() {

    const elements = {
        total: document.getElementById("incident-total"),
        open: document.getElementById("incident-open"),
        resolved: document.getElementById("incident-resolved"),
        critical: document.getElementById("incident-critical"),
        warning: document.getElementById("incident-warning"),
        list: document.getElementById("incident-list"),
        updated: document.getElementById("incident-updated")
    };

    try {
        const [summaryResponse, incidentsResponse] = await Promise.all([
            fetch(`${API}/incidents/summary`),
            fetch(`${API}/incidents?limit=100`)
        ]);

        if (!summaryResponse.ok || !incidentsResponse.ok) {
            throw new Error("Unable to retrieve incident information");
        }

        const [summary, incidentData] = await Promise.all([
            summaryResponse.json(),
            incidentsResponse.json()
        ]);

        const incidents = incidentData.incidents || [];

        elements.total.textContent = summary.total_incidents ?? 0;
        elements.open.textContent = summary.open_incidents ?? 0;
        elements.resolved.textContent = summary.resolved_incidents ?? 0;
        elements.critical.textContent = summary.critical_incidents ?? 0;
        elements.warning.textContent = summary.warning_incidents ?? 0;

        elements.list.innerHTML = "";

        if (incidents.length === 0) {
            elements.list.textContent = "No incidents recorded yet.";
        } else {
            incidents.forEach(incident => {
                const item = createElement("div", undefined, "card");

                item.appendChild(
                    createElement(
                        "h4",
                        `${incident.title} (${incident.incident_id})`
                    )
                );

                item.appendChild(
                    createElement(
                        "p",
                        `Severity: ${incident.severity} | ` +
                        `Status: ${incident.status} | ` +
                        `Resource: ${incident.primary_resource}`
                    )
                );

                item.appendChild(
                    createElement(
                        "p",
                        `First seen: ${incident.first_seen} | ` +
                        `Last seen: ${incident.last_seen} | ` +
                        `Events: ${incident.event_count}`
                    )
                );

                const viewButton = createElement(
                    "button",
                    "View Incident Details"
                );

                viewButton.type = "button";

                viewButton.addEventListener("click", () => {
                    loadIncidentDetails(incident.incident_id);
                });

                item.appendChild(viewButton);
                elements.list.appendChild(item);
            });
        }

        elements.updated.textContent =
            "Incident data last checked: " +
            new Date().toLocaleTimeString();

    } catch (error) {
        console.error("Incident management error:", error);

        elements.total.textContent = "Unavailable";
        elements.open.textContent = "Unavailable";
        elements.resolved.textContent = "Unavailable";
        elements.critical.textContent = "Unavailable";
        elements.warning.textContent = "Unavailable";

        elements.list.textContent =
            "Unable to load incident information.";

        elements.updated.textContent =
            "Incident data unavailable.";
    }
}


// ==========================================
// 9. LOAD SELECTED INCIDENT DETAILS
// ==========================================

async function loadIncidentDetails(incidentId) {

    const detailElement = document.getElementById("incident-detail");
    const rcaPanel = document.getElementById("rca-panel");
    const rcaResult = document.getElementById("rca-result");
    const rcaStatus = document.getElementById("rca-status");
    const rcaButton = document.getElementById("run-rca-button");

    selectedIncidentId = incidentId;

    detailElement.textContent = "Loading incident details...";

    rcaPanel.style.display = "block";
    rcaResult.innerHTML = "";
    rcaStatus.textContent = "Checking for saved RCA analysis...";

    rcaButton.disabled = rcaRequestInProgress;
    rcaButton.textContent = "Run AI RCA";

    try {
        const response = await fetch(
            `${API}/incidents/${encodeURIComponent(incidentId)}`
        );

        if (!response.ok) {
            throw new Error("Unable to load incident details");
        }

        const data = await response.json();

        if (selectedIncidentId !== incidentId) return;

        const incident = data.incident;
        const alerts = data.linked_alerts || [];

        detailElement.innerHTML = "";

        detailElement.appendChild(
            createElement("h4", incident.title)
        );

        detailElement.appendChild(
            createElement(
                "p",
                incident.description || "No description available."
            )
        );

        detailElement.appendChild(
            createElement(
                "p",
                `Incident ID: ${incident.incident_id} | ` +
                `Severity: ${incident.severity} | Status: ${incident.status}`
            )
        );

        detailElement.appendChild(
            createElement(
                "p",
                `Primary Resource: ${incident.primary_resource}`
            )
        );

        detailElement.appendChild(
            createElement(
                "p",
                `Total Events: ${incident.event_count} | ` +
                `Linked Alerts: ${data.linked_alert_count}`
            )
        );

        detailElement.appendChild(
            createElement("h4", "Linked Alerts")
        );

        if (alerts.length === 0) {
            detailElement.appendChild(
                createElement("p", "No linked alerts found.")
            );
        } else {
            alerts.forEach(alert => {
                const alertItem = createElement(
                    "div",
                    undefined,
                    String(alert.severity || "warning").toLowerCase()
                );

                alertItem.appendChild(
                    createElement(
                        "p",
                        `${alert.severity} - ${alert.resource} | Status: ${alert.status}`
                    )
                );

                alertItem.appendChild(
                    createElement("p", alert.message)
                );

                alertItem.appendChild(
                    createElement(
                        "p",
                        `Time: ${alert.timestamp} | Alert ID: ${alert.alert_id}`
                    )
                );

                detailElement.appendChild(alertItem);
            });
        }

        await loadSavedRCA(incidentId);

    } catch (error) {
        console.error("Incident details error:", error);

        if (selectedIncidentId === incidentId) {
            detailElement.textContent =
                "Unable to load the selected incident details.";

            rcaStatus.textContent =
                "Incident details unavailable.";
        }
    }
}


// ==========================================
// 10. LOAD PREVIOUSLY SAVED RCA
// ==========================================

async function loadSavedRCA(incidentId) {

    const rcaStatus = document.getElementById("rca-status");
    const rcaResult = document.getElementById("rca-result");

    rcaStatus.textContent = "Checking saved RCA history...";

    try {
        const response = await fetch(
            `${API}/incidents/${encodeURIComponent(incidentId)}/rca`
        );

        if (!response.ok) {
            throw new Error("Unable to retrieve saved RCA");
        }

        const data = await response.json();

        if (selectedIncidentId !== incidentId) return;

        if (!data.found) {
            rcaStatus.textContent =
                "No saved RCA exists for this incident. Run AI RCA to investigate.";

            rcaResult.innerHTML = "";
            return;
        }

        rcaStatus.textContent =
            "Previously saved RCA analysis loaded successfully.";

        renderRCA(data);

    } catch (error) {
        console.error("Saved RCA retrieval error:", error);

        if (selectedIncidentId === incidentId) {
            rcaStatus.textContent =
                "Unable to retrieve saved RCA. You can try running a new analysis.";
        }
    }
}


// ==========================================
// 11. RUN AI RCA
// ==========================================

async function runIncidentRCA() {

    if (!selectedIncidentId || rcaRequestInProgress) {
        return;
    }

    const incidentId = selectedIncidentId;

    const button = document.getElementById("run-rca-button");
    const status = document.getElementById("rca-status");
    const result = document.getElementById("rca-result");

    rcaRequestInProgress = true;

    button.disabled = true;
    button.textContent = "Analyzing incident...";

    status.textContent =
        "Collecting evidence and running local AI analysis. Please wait.";

    result.innerHTML = "";

    try {
        const response = await fetch(
            `${API}/incidents/${encodeURIComponent(incidentId)}/rca`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                }
            }
        );

        const data = await response.json();

        if (!response.ok || !data.success) {
            throw new Error(
                data.detail || data.error || "RCA analysis failed"
            );
        }

        if (selectedIncidentId !== incidentId) return;

        status.textContent = data.saved
            ? "AI RCA completed and saved successfully."
            : "AI RCA completed.";

        renderRCA(data);

    } catch (error) {
        console.error("RCA execution error:", error);

        if (selectedIncidentId === incidentId) {
            status.textContent = "RCA analysis failed: " + error.message;

            result.textContent =
                "Unable to complete AI Root Cause Analysis.";
        }

    } finally {
        rcaRequestInProgress = false;

        button.disabled = false;

        button.textContent = selectedIncidentId
            ? "Run AI RCA Again"
            : "Run AI RCA";
    }
}


// ==========================================
// 12. RENDER A LIST OF EXPLAINABILITY ITEMS
// ==========================================

function renderVerifiedFacts(parent, facts) {

    if (facts.length === 0) {
        addEmptyMessage(parent, "No verified facts available.");
        return;
    }

    facts.forEach(fact => {
        const item = createElement("div", undefined, "evidence-item");

        const claim = typeof fact === "string"
            ? fact
            : fact.claim || "No claim description available.";

        item.appendChild(createElement("p", claim));

        if (typeof fact === "object" && fact.evidence_reference) {
            item.appendChild(
                createElement(
                    "span",
                    `Evidence: ${fact.evidence_reference}`,
                    "reference-tag"
                )
            );
        }

        parent.appendChild(item);
    });
}


function renderContradictions(parent, contradictions) {

    if (contradictions.length === 0) {
        addEmptyMessage(parent, "No contradictions detected.");
        return;
    }

    contradictions.forEach(itemData => {
        const item = createElement("div", undefined, "evidence-item");

        const message = typeof itemData === "string"
            ? itemData
            : itemData.message || "No contradiction description available.";

        item.appendChild(createElement("p", message));

        if (typeof itemData === "object") {
            const references = [];

            if (itemData.alert_reference) {
                references.push(itemData.alert_reference);
            }

            if (itemData.metric_reference) {
                references.push(itemData.metric_reference);
            }

            if (references.length > 0) {
                item.appendChild(
                    createElement(
                        "span",
                        `References: ${references.join(" ↔ ")}`,
                        "reference-tag"
                    )
                );
            }
        }

        parent.appendChild(item);
    });
}


function renderSimpleList(parent, items, emptyMessage) {

    if (items.length === 0) {
        addEmptyMessage(parent, emptyMessage);
        return;
    }

    items.forEach(item => {
        const message = typeof item === "string"
            ? item
            : item.message || item.description || JSON.stringify(item);

        parent.appendChild(
            createElement("p", `• ${message}`, "evidence-item")
        );
    });
}


// ==========================================
// 13. RENDER EVIDENCE REGISTER
// ==========================================

function renderEvidenceRegister(parent, evidenceRegister) {

    if (evidenceRegister.length === 0) {
        addEmptyMessage(parent, "No evidence register entries available.");
        return;
    }

    evidenceRegister.forEach(evidence => {

        const item = createElement("div", undefined, "evidence-item");

        const heading = createElement(
            "div",
            `${evidence.reference || "Unknown reference"} — ${evidence.category || "EVIDENCE"}`,
            "evidence-heading"
        );

        item.appendChild(heading);

        item.appendChild(
            createElement(
                "p",
                evidence.description || "No description available."
            )
        );

        if (evidence.timestamp) {
            item.appendChild(
                createElement(
                    "span",
                    `Time: ${formatTimestamp(evidence.timestamp)}`,
                    "reference-tag"
                )
            );
        }

        parent.appendChild(item);
    });
}


// ==========================================
// 14. RENDER KNOWLEDGE REFERENCES
// ==========================================

function renderKnowledgeReferences(parent, references) {

    if (references.length === 0) {
        addEmptyMessage(parent, "No retrieved knowledge references.");
        return;
    }

    references.forEach(reference => {

        const item = createElement("div", undefined, "evidence-item");

        item.appendChild(
            createElement(
                "h4",
                `${reference.reference || "Knowledge"} — ${reference.title || "Untitled"}`
            )
        );

        item.appendChild(
            createElement(
                "p",
                `Source: ${reference.source || "Unavailable"}`
            )
        );

        if (reference.similarity_score !== undefined) {
            item.appendChild(
                createElement(
                    "p",
                    `Similarity score: ${reference.similarity_score}`
                )
            );
        }

        item.appendChild(
            createElement(
                "span",
                "Retrieved guidance — not verified incident evidence",
                "reference-tag"
            )
        );

        parent.appendChild(item);
    });
}


// ==========================================
// 15. EXTRACT UNVERIFIED AI HYPOTHESES
// ==========================================

function extractAIHypotheses(report) {

    if (!report) {
        return "No AI-generated hypotheses available.";
    }

    const marker = "AI-GENERATED HYPOTHESES (NOT VERIFIED):";
    const index = report.indexOf(marker);

    if (index === -1) {
        return "The report does not contain a separate AI hypothesis section.";
    }

    return report
        .substring(index + marker.length)
        .trim();
}


// ==========================================
// 16. DISPLAY COMPLETE EXPLAINABLE RCA
// ==========================================

function renderRCA(data) {

    const result = document.getElementById("rca-result");

    result.innerHTML = "";

    const validation = data.python_validation || {};
    const explainability = data.explainability || {};

    const counts = data.evidence_counts || {};

    // Support both POST and GET response structures.
    const confidence =
        data.confidence ||
        explainability.confidence ||
        {
            ai_confidence: "UNAVAILABLE",
            confidence_ceiling: validation.confidence_ceiling || "UNAVAILABLE",
            final_confidence: validation.confidence_ceiling || "UNAVAILABLE"
        };

    const facts = getArray(
        explainability.verified_facts || validation.verified_facts
    );

    const contradictions = getArray(
        explainability.contradictions || validation.findings
    );

    const warnings = getArray(
        explainability.warnings || validation.warnings
    );

    const missingEvidence = getArray(
        explainability.missing_evidence || validation.missing_evidence
    );

    const evidenceRegister = getArray(
        explainability.evidence_register
    );

    const knowledgeReferences = getArray(
        explainability.knowledge_references
    );

    const confidenceReasons = getArray(
        explainability.confidence_reasons
    );

    const rootCauseEstablished =
        explainability.root_cause_established === true;

    const report = data.rca_analysis || "No RCA report available.";


    // --------------------------------------
    // A. RCA RECORD INFORMATION
    // --------------------------------------

    const recordCard = createCard("Analysis Record");

    addTextItem(
        recordCard,
        `Record ID: ${data.rca_result_id ?? "Not available"}`
    );

    addTextItem(
        recordCard,
        `Incident ID: ${data.incident_id || "Unavailable"}`
    );

    addTextItem(
        recordCard,
        `Engine: ${data.analysis_engine || "Unknown"}`
    );

    addTextItem(
        recordCard,
        `Created: ${formatTimestamp(data.created_at)}`
    );

    result.appendChild(recordCard);


    // --------------------------------------
    // B. ROOT CAUSE ASSESSMENT
    // --------------------------------------

    const rootCauseCard = createCard(
        "Root Cause Assessment",
        rootCauseEstablished ? "success-card" : "warning-card"
    );

    const rootCauseStatus = rootCauseEstablished
        ? "Root cause established by validation."
        : "Root cause NOT established.";

    rootCauseCard.appendChild(
        createElement(
            "span",
            rootCauseStatus,
            rootCauseEstablished ? "status-label success" : "status-label warning"
        )
    );

    addTextItem(
        rootCauseCard,
        explainability.explanation ||
        "The available evidence does not automatically establish a technical root cause."
    );

    result.appendChild(rootCauseCard);


    // --------------------------------------
    // C. CONFIDENCE
    // --------------------------------------

    const confidenceCard = createCard("Confidence Assessment");

    const finalConfidence =
        confidence.final_confidence || "UNAVAILABLE";

    confidenceCard.appendChild(
        createElement(
            "span",
            `FINAL CONFIDENCE: ${finalConfidence}`,
            `confidence-label ${String(finalConfidence).toLowerCase()}`
        )
    );

    addTextItem(
        confidenceCard,
        `AI-reported confidence: ${confidence.ai_confidence || "Unavailable"}`
    );

    addTextItem(
        confidenceCard,
        `Python confidence ceiling: ${confidence.confidence_ceiling || "Unavailable"}`
    );

    addTextItem(
        confidenceCard,
        `Final enforced confidence: ${finalConfidence}`
    );

    confidenceCard.appendChild(
        createElement("h4", "Why this confidence level?")
    );

    renderSimpleList(
        confidenceCard,
        confidenceReasons,
        "No confidence explanation available."
    );

    result.appendChild(confidenceCard);


    // --------------------------------------
    // D. EVIDENCE SUMMARY
    // --------------------------------------

    const evidenceCard = createCard("Evidence Summary");

    addTextItem(
        evidenceCard,
        `Alerts: ${counts.alerts ?? 0}`
    );

    addTextItem(
        evidenceCard,
        `Metrics: ${counts.metrics ?? 0}`
    );

    addTextItem(
        evidenceCard,
        `Logs: ${counts.logs ?? 0}`
    );

    addTextItem(
        evidenceCard,
        `Events: ${counts.events ?? 0}`
    );

    result.appendChild(evidenceCard);


    // --------------------------------------
    // E. VERIFIED FACTS
    // --------------------------------------

    const factsCard = createCard("Verified Facts");

    renderVerifiedFacts(factsCard, facts);

    result.appendChild(factsCard);


    // --------------------------------------
    // F. CONTRADICTORY EVIDENCE
    // --------------------------------------

    const contradictionsCard = createCard(
        "Contradictory Evidence",
        contradictions.length > 0 ? "warning-card" : ""
    );

    renderContradictions(contradictionsCard, contradictions);

    result.appendChild(contradictionsCard);


    // --------------------------------------
    // G. EVIDENCE WARNINGS
    // --------------------------------------

    const warningsCard = createCard("Evidence Warnings");

    renderSimpleList(
        warningsCard,
        warnings,
        "No validation warnings."
    );

    result.appendChild(warningsCard);


    // --------------------------------------
    // H. MISSING EVIDENCE
    // --------------------------------------

    const missingCard = createCard(
        "Missing Evidence",
        missingEvidence.length > 0 ? "warning-card" : ""
    );

    renderSimpleList(
        missingCard,
        missingEvidence,
        "No missing evidence reported."
    );

    result.appendChild(missingCard);


    // --------------------------------------
    // I. EVIDENCE REGISTER
    // --------------------------------------

    const registerCard = createCard(
        "Evidence Register",
        "full-width-card"
    );

    addTextItem(
        registerCard,
        "Each reference identifies a collected evidence item used during validation."
    );

    renderEvidenceRegister(registerCard, evidenceRegister);

    result.appendChild(registerCard);


    // --------------------------------------
    // J. KNOWLEDGE REFERENCES
    // --------------------------------------

    const knowledgeCard = createCard(
        "Retrieved Operational Knowledge",
        "full-width-card"
    );

    renderKnowledgeReferences(
        knowledgeCard,
        knowledgeReferences
    );

    result.appendChild(knowledgeCard);


    // --------------------------------------
    // K. UNVERIFIED AI HYPOTHESES
    // --------------------------------------

    const hypothesisCard = createCard(
        "AI-Generated Hypotheses — NOT VERIFIED",
        "full-width-card warning-card"
    );

    addTextItem(
        hypothesisCard,
        "The following text is generated by the local LLM. It is not independently verified and must not be treated as supporting evidence."
    );

    const hypothesisText = createElement(
        "pre",
        extractAIHypotheses(report),
        "hypothesis-text"
    );

    hypothesisCard.appendChild(hypothesisText);

    result.appendChild(hypothesisCard);


    // --------------------------------------
    // L. COMPLETE RCA REPORT
    // --------------------------------------

    const reportCard = createCard(
        "Complete RCA Report",
        "full-width-card"
    );

    const reportElement = createElement(
        "pre",
        report,
        "rca-report-text"
    );

    reportCard.appendChild(reportElement);

    result.appendChild(reportCard);
}


// ==========================================
// 17. INITIAL DASHBOARD LOAD
// ==========================================

async function loadDashboard() {

    await Promise.all([
        loadMetrics(),
        loadActiveAlerts(),
        loadAlertHistory(),
        checkBackendConnection(),
        loadAWSStatus(),
        loadEC2Instances(),
        loadKubernetesMonitoring(),
        loadIncidentManagement()
    ]);
}


// ==========================================
// 18. RCA BUTTON EVENT
// ==========================================

document.getElementById("run-rca-button").addEventListener(
    "click",
    runIncidentRCA
);


// ==========================================
// 19. START DASHBOARD
// ==========================================

loadDashboard();


// ==========================================
// 20. AUTOMATIC REFRESH
// ==========================================

// System monitoring: every 5 seconds
setInterval(() => {
    loadMetrics();
    loadActiveAlerts();
    checkBackendConnection();
}, 5000);


// AWS monitoring: every 60 seconds
setInterval(() => {
    loadAWSStatus();
    loadEC2Instances();
}, 60000);


// Alert history: every 30 seconds
setInterval(() => {
    loadAlertHistory();
}, 30000);


// Kubernetes monitoring: every 30 seconds
setInterval(() => {
    loadKubernetesMonitoring();
}, 30000);


// Incident management: every 30 seconds
setInterval(() => {
    loadIncidentManagement();
}, 30000);
