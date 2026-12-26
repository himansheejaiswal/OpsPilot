
from datetime import datetime, timedelta, timezone
from botocore.exceptions import BotoCoreError, ClientError
from cloud.aws_client import AWSClient


class CloudWatchMonitor:

    def __init__(self):
        self.aws = AWSClient()
        self.cloudwatch = self.aws.get_cloudwatch_client()

    def get_available_metrics(self):
        try:
            response = self.cloudwatch.list_metrics(
                Namespace="AWS/EC2"
            )

            metrics = []

            for metric in response.get("Metrics", []):
                metrics.append({
                    "namespace": metric.get("Namespace"),
                    "metric_name": metric.get("MetricName"),
                    "dimensions": metric.get("Dimensions", [])
                })

            return {
                "success": True,
                "count": len(metrics),
                "metrics": metrics
            }

        except (BotoCoreError, ClientError) as error:
            return {
                "success": False,
                "error": str(error)
            }


if __name__ == "__main__":
    monitor = CloudWatchMonitor()
    result = monitor.get_available_metrics()

    print("\nOpsPilot CloudWatch Monitoring")
    print("------------------------------")
    print(result)
