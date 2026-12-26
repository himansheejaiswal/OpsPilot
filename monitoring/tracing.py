
import os

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter

# Identify the OpsPilot service
resource = Resource.create({
    "service.name": "opspilot-backend"
})

# Configure tracing provider
provider = TracerProvider(resource=resource)

# Use Docker hostname by default.
# Override with localhost when running tests on Windows.
jaeger_endpoint = os.getenv(
    "OPSPILOT_OTLP_ENDPOINT",
    "http://jaeger:4317"
)

jaeger_exporter = OTLPSpanExporter(
    endpoint=jaeger_endpoint,
    insecure=True
)

jaeger_processor = BatchSpanProcessor(jaeger_exporter)
provider.add_span_processor(jaeger_processor)

# Set the global tracing provider
trace.set_tracer_provider(provider)

# Get a tracer for OpsPilot
tracer = trace.get_tracer("opspilot")
