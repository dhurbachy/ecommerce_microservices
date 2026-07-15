from fastapi import HTTPException, status
from aiokafka import AIOKafkaProducer
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError
from config import settings

kafka_resources = {}

async def init_kafka_producer():
    """Initializes topics and starts the Kafka producer wrapper."""
    
    # 1. 🚀 Programmatically ensure the topic exists BEFORE starting the producer
    admin = AIOKafkaAdminClient(bootstrap_servers=settings.KAFKA_BOOTSTARP_SERVERS)
    await admin.start()
    try:
        new_topic = NewTopic(
            name=settings.KAFKA_TOPIC, 
            num_partitions=1, 
            replication_factor=1
        )
        await admin.create_topics(new_topics=[new_topic])
        print(f"✅ Successfully created missing Kafka topic: {settings.KAFKA_TOPIC}")
    except TopicAlreadyExistsError:
        print(f"ℹ️ Kafka topic '{settings.kafka_order_topic}' already exists. Skipping creation.")
    finally:
        await admin.close()

    # 2. Start the actual producer client safely
    producer = AIOKafkaProducer(
        bootstrap_servers=settings.KAFKA_BOOTSTARP_SERVERS,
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
    if "producer" in kafka_resources:
        await kafka_resources["producer"].stop()

def get_kafka_producer() -> AIOKafkaProducer:
    producer = kafka_resources.get("producer")
    if not producer:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, 
            detail="Kafka broker connection unavailable"
        )
    return producer
