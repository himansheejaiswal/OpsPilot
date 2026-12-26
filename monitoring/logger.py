
import logging
import json
from pathlib import Path
from logging.handlers import RotatingFileHandler


# Find the project root directory
project_folder = Path(__file__).resolve().parent.parent

# Create logs directory
logs_folder = project_folder / "logs"
logs_folder.mkdir(parents=True, exist_ok=True)

# Log file location
log_file = logs_folder / "opspilot.log"


# Custom JSON formatter
class JSONFormatter(logging.Formatter):

    def format(self, record):

        log_data = {
            "timestamp": self.formatTime(
                record, "%Y-%m-%d %H:%M:%S"
            ),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage()
        }

        # Include traceback for exceptions
        if record.exc_info:
            log_data["exception"] = self.formatException(
                record.exc_info
            )

        return json.dumps(log_data)


# Create logger
logger = logging.getLogger("opspilot")
logger.setLevel(logging.INFO)

# Prevent duplicate handlers
if not logger.handlers:

    handler = RotatingFileHandler(
        log_file,
        maxBytes=5 * 1024 * 1024,
        backupCount=3,
        encoding="utf-8"
    )

    handler.setFormatter(JSONFormatter())

    logger.addHandler(handler)


# Return the shared logger
def get_logger():
    return logger


# Retrieve recent application logs
def get_recent_logs(limit=50):

    recent_logs = []

    if not log_file.exists():
        return recent_logs

    with open(log_file, "r", encoding="utf-8") as file:

        lines = file.readlines()

    for line in lines[-limit:]:

        try:
            recent_logs.append(json.loads(line))

        except json.JSONDecodeError:
            continue

    return recent_logs
