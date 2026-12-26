
import pandas as pd
from sklearn.ensemble import IsolationForest

from database import SessionLocal
from models import Metric


class AnomalyDetector:

    def __init__(self):
        self.model = IsolationForest(
            n_estimators=100,
            contamination=0.05,
            random_state=42
        )

        self.features = [
            "cpu_usage",
            "ram_usage",
            "disk_usage"
        ]

        self.is_trained = False

    def load_training_data(self):
        db = SessionLocal()

        try:
            records = (
                db.query(Metric)
                .order_by(Metric.id.desc())
                .limit(10000)
                .all()
            )

            if not records:
                raise ValueError("No historical metrics found")

            data = [
                {
                    "cpu_usage": record.cpu_usage,
                    "ram_usage": record.ram_usage,
                    "disk_usage": record.disk_usage
                }
                for record in records
            ]

            dataframe = pd.DataFrame(data)

            dataframe = dataframe.replace(
                [float("inf"), float("-inf")],
                float("nan")
            ).dropna()

            if len(dataframe) < 100:
                raise ValueError(
                    "At least 100 valid metric records are required"
                )

            return dataframe

        finally:
            db.close()

    def train(self):
        dataframe = self.load_training_data()

        self.model.fit(dataframe[self.features])
        self.is_trained = True

        return {
            "success": True,
            "model": "Isolation Forest",
            "training_records": len(dataframe),
            "contamination": 0.05
        }

    def detect(self, metrics):
        if not self.is_trained:
            self.train()

        input_data = pd.DataFrame([{
            feature: float(metrics[feature])
            for feature in self.features
        }])

        prediction = self.model.predict(input_data)[0]
        anomaly_score = self.model.decision_function(input_data)[0]

        return {
            "is_anomaly": bool(prediction == -1),
            "status": "ANOMALY" if prediction == -1 else "NORMAL",
            "anomaly_score": round(float(anomaly_score), 4)
        }

    def test_detection(self):
        test_cases = {
            "Normal Behaviour": {
                "cpu_usage": 10,
                "ram_usage": 26,
                "disk_usage": 1
            },
            "High CPU Usage": {
                "cpu_usage": 99,
                "ram_usage": 26,
                "disk_usage": 1
            },
            "High RAM Usage": {
                "cpu_usage": 10,
                "ram_usage": 99,
                "disk_usage": 1
            },
            "High Disk Usage": {
                "cpu_usage": 10,
                "ram_usage": 26,
                "disk_usage": 99
            },
            "Extreme System Load": {
                "cpu_usage": 99,
                "ram_usage": 99,
                "disk_usage": 99
            }
        }

        print("\n===== OpsPilot ML Test Results =====")

        for name, metrics in test_cases.items():
            result = self.detect(metrics)

            print(f"\nTest: {name}")
            print(f"Metrics: {metrics}")
            print(f"Prediction: {result['status']}")
            print(f"Anomaly Score: {result['anomaly_score']}")

if __name__ == "__main__":
    detector = AnomalyDetector()

    training_result = detector.train()
    print("\nTraining:", training_result)

    detector.test_detection()
