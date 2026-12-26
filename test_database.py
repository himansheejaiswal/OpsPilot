
from monitoring.metrics_collector import collect_metrics
from db_operations import save_metric


# Collect actual system metrics
metrics = collect_metrics()

print("Collected Metrics:")
print(metrics)

# Save metrics into SQLite
save_metric(metrics)

print("Database test completed!")
