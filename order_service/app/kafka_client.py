from fastapi import HTTPException, status
from aiokafka import AIOKafkaProducer
from config import settings

# Global dictionary placeholder to store the live producer instance safely
kafka_resources = {}

async def init_kafka_producer():
    """Initializes the Kafka producer wrapper using settings."""
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.kafka_bootstrap_servers,
        # acks=settings.kafka_acks,
        # retries=settings.kafka_retries,
        # retry_backoff_ms=settings.kafka_retry_backoff_ms,
        # request_timeout_ms=settings.kafka_request_timeout_ms,
        # linger_ms=settings.kafka_linger_ms,
        # batch_size=settings.kafka_batch_size,
        # security_protocol=settings.kafka_security_protocol,
        # sasl_mechanism=settings.kafka_sasl_mechanism,
        # sasl_plain_username=settings.kafka_sasl_username,
        # sasl_plain_password=settings.kafka_sasl_password,
    )
    await producer.start()
    kafka_resources["producer"] = producer

async def close_kafka_producer():
    """Clean shutdown for Kafka connections."""
    if "producer" in kafka_resources:
        await kafka_resources["producer"].stop()

def get_kafka_producer() -> AIOKafkaProducer:
    """Dependency Injection provider function for API routes."""
    producer = kafka_resources.get("producer")
    if not producer:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, 
            detail="Kafka broker connection unavailable"
        )
    return producer
