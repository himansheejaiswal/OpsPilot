
# OpsPilot Operational Knowledge Base

## 1. High CPU Usage

### Symptoms
- CPU utilization remains consistently above 85%.
- Application response time increases.
- Services may become slow or unresponsive.
- CPU-related monitoring alerts are generated.

### Possible Causes
- High application workload.
- Infinite loops or inefficient application code.
- Too many concurrent processes.
- CPU resource limits in containers.
- Kubernetes workloads competing for CPU resources.

### Investigation
- Check CPU usage over time.
- Compare CPU metrics with application logs.
- Inspect running processes.
- Check Kubernetes pod CPU requests and limits.
- Compare CPU usage before and after the incident.

### Recommended Actions
- Identify the process consuming excessive CPU.
- Inspect application logs for repeated operations.
- Review container CPU limits.
- Consider scaling the workload if evidence supports it.
- Verify CPU utilization after any remediation.

### Recovery Verification
- CPU usage should return to an acceptable range.
- Application response time should improve.
- No new related CPU alerts should appear.

---

## 2. High RAM Usage

### Symptoms
- RAM utilization remains above 90%.
- Applications experience slow responses.
- Containers may restart.
- Kubernetes pods may enter OOMKilled state.

### Possible Causes
- Memory leaks.
- Excessive application workload.
- Large in-memory datasets.
- Insufficient container memory limits.
- Too many concurrent processes.

### Investigation
- Inspect RAM usage trends.
- Review container memory consumption.
- Check Kubernetes pod restart counts.
- Search logs for out-of-memory errors.
- Inspect pod termination reasons.

### Recommended Actions
- Identify memory-intensive processes.
- Investigate possible memory leaks.
- Review container memory requests and limits.
- Optimize memory usage.
- Scale resources only when supported by evidence.

### Recovery Verification
- Memory utilization should decrease.
- Pod restarts should stop.
- OOMKilled events should not continue.

---

## 3. High Disk Usage

### Symptoms
- Disk utilization remains above 90%.
- Applications fail to write files.
- Logs cannot be written.
- Database operations may fail.

### Possible Causes
- Excessive log generation.
- Temporary files accumulating.
- Database growth.
- Insufficient disk capacity.
- Uncontrolled file retention.

### Investigation
- Check filesystem utilization.
- Identify directories consuming storage.
- Inspect log file sizes.
- Check database storage growth.
- Review temporary file accumulation.

### Recommended Actions
- Identify unnecessary files.
- Review log rotation settings.
- Apply approved retention policies.
- Investigate database storage growth.
- Never delete files without verifying their purpose.

### Recovery Verification
- Disk utilization should decrease.
- Applications should successfully write files.
- Disk-related alerts should stop.

---

## 4. Kubernetes Pod Restarts

### Symptoms
- Pod restart count increases.
- Pods repeatedly enter CrashLoopBackOff.
- Application availability decreases.
- Deployment readiness decreases.

### Possible Causes
- Application startup failures.
- Memory limit exceeded.
- Failed health checks.
- Incorrect environment configuration.
- Dependency connection failures.

### Investigation
- Inspect pod status and restart count.
- Review pod logs.
- Inspect previous container logs.
- Check Kubernetes events.
- Review readiness and liveness probes.
- Inspect resource requests and limits.

### Recommended Actions
- Identify the actual container failure reason.
- Correct application configuration if confirmed.
- Review resource limits.
- Investigate failing health checks.
- Restart workloads only when justified and approved.

### Recovery Verification
- Pods should reach Running state.
- Restart counts should stabilize.
- Deployment replicas should become ready.
- Application health checks should pass.

---

## 5. Kubernetes Deployment Not Ready

### Symptoms
- Ready replicas are fewer than desired replicas.
- Application availability decreases.
- Deployment rollout does not complete.

### Possible Causes
- Pod startup failure.
- Image pull errors.
- Insufficient cluster resources.
- Failed health checks.
- Incorrect deployment configuration.

### Investigation
- Inspect deployment replica counts.
- Inspect pod status.
- Review Kubernetes events.
- Check image pull errors.
- Inspect application logs.
- Review rollout status.

### Recommended Actions
- Identify the specific failing pod.
- Verify the container image.
- Review resource availability.
- Correct configuration problems.
- Apply changes through an approved deployment process.

### Recovery Verification
- Ready replicas should match desired replicas.
- Pods should remain healthy.
- Deployment rollout should complete successfully.

---

## 6. General Incident Investigation Principles

- Never assume an alert alone proves the root cause.
- Compare alert values with collected metrics.
- Use timestamps to correlate metrics, logs and events.
- Identify missing or contradictory evidence.
- Distinguish verified facts from AI-generated hypotheses.
- Never claim a root cause without sufficient evidence.
- Prefer investigation recommendations before remediation.
- Verify recovery using fresh telemetry.
- Destructive operations must never be automatically executed.
