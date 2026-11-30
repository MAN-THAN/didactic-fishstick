import os

from opentelemetry import trace, metrics
from opentelemetry.sdk.resources import Resource

from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader

from opentelemetry.exporter.otlp.proto.http.trace_exporter import (
    OTLPSpanExporter
)

from opentelemetry.exporter.otlp.proto.http.metric_exporter import (
    OTLPMetricExporter
)

from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor


def setup_telemetry(app, db_engine=None):

    # Application metadata
    resource = Resource.create({
        "service.name": os.getenv(
            "OTEL_SERVICE_NAME",
            "ai-task-manager-api"
        ),
        "service.version": "1.0.0",
        "deployment.environment.name": os.getenv(
            "ENVIRONMENT",
            "development"
        )
    })

    # ----------------------------
    # 1. Tracing configuration
    # ----------------------------

    tracer_provider = TracerProvider(
        resource=resource
    )

    trace_exporter = OTLPSpanExporter()

    tracer_provider.add_span_processor(
        BatchSpanProcessor(trace_exporter)
    )

    trace.set_tracer_provider(tracer_provider)

    # ----------------------------
    # 2. Metrics configuration
    # ----------------------------

    metric_exporter = OTLPMetricExporter()

    metric_reader = PeriodicExportingMetricReader(
        metric_exporter,
        export_interval_millis=15000
    )

    meter_provider = MeterProvider(
        resource=resource,
        metric_readers=[metric_reader]
    )

    metrics.set_meter_provider(meter_provider)

    # ----------------------------
    # 3. FastAPI instrumentation
    # ----------------------------

    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=tracer_provider,
        meter_provider=meter_provider,
        excluded_urls="health,docs,openapi.json"
    )

    # ----------------------------
    # 4. SQLAlchemy instrumentation
    # ----------------------------

    if db_engine is not None:

        SQLAlchemyInstrumentor().instrument(
        engine=db_engine
    )

    # ----------------------------
    # 5. Outgoing HTTP instrumentation
    # ----------------------------

    HTTPXClientInstrumentor().instrument()

    return tracer_provider, meter_provider