from fastapi import HTTPException, status
from aiokafka import AIOKafkaProducer,AIOKafkaConsumer,OffsetAndMetadata
from aiokafka.admin import AIOKafkaAdminClient, NewTopic
from aiokafka.errors import TopicAlreadyExistsError
from config import settings
import asyncio
import json
import uuid
from services.product_service import ProductService
from database import SessionLocal
kafka_resources = {}

kafka_consumer_resources = {
    "consumer": None,
    "task": None,
    "running": False
}

async def init_kafka_producer():
    """Initializes topics and starts the Kafka producer wrapper."""
    
    # 1. 🚀 Programmatically ensure the topic exists BEFORE starting the producer
    admin = AIOKafkaAdminClient(bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS)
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
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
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


async def _message_polling_loop():
    """Background loop that continuously fetches incoming messages."""
    consumer = kafka_consumer_resources["consumer"]
    print(f"🚀 Kafka Consumer loop active. Polling topic: '{settings.KAFKA_CONSUME_TOPIC}'")
    
    try:
        while kafka_consumer_resources["running"]:
            try:
                # Poll with a 1-second timeout so the loop stays responsive to shutdown signals
                msg_set = await consumer.getmany(timeout_ms=1000)
                
                for tp, messages in msg_set.items():
                    for msg in messages:
                        payload = msg.value.decode("utf-8")
                        print(f"📥 [Consumer] Received on partition {tp.partition}: {payload}")
                        
                        # Add your message parsing or DB processing tasks here
                        async with SessionLocal() as db:
                            try:
                                event_data=json.loads(payload)
                                if event_data.get("event_type")=="ORDER_CREATED":
                                    items=event_data.get('items',[])
                                    for item in items:
                                        product_id_str=item.get('product_id')
                                        quantity=item.get("quanitity",0)
                                        product_uuid=uuid.UUID(product_id_str)
                                        quantity_delta = -abs(int(item.get("quantity", 0)))
                                        await ProductService.update_inventory_stock(
                                            product_id=product_uuid,
                                            quantity_delta=quantity_delta,
                                            db=db

                                        )
                                tp_meta = {tp: OffsetAndMetadata(msg.offset + 1, "")}
                                await consumer.commit(tp_meta)
                                print(f"✅ [Kafka] Successfully committed offset {msg.offset + 1} for partition {tp.partition}")
                            
                            except json.JSONDecodeError:
                                print(f"❌ Failed to parse JSON payload on partition {tp.partition}")
                            except ValueError as ve:
                                    print(f"⚠️ Validation error (e.g., Insufficient stock or bad UUID): {ve}")
                            except Exception as msg_error:
                                    print(f"❌ Failed processing individual message: {msg_error}")
                        
            except Exception as loop_error:
                print(f"⚠️ Error inside consumer execution loop: {loop_error}")
                await asyncio.sleep(2)  # Prevent high-frequency spinning on broken states
                
    except asyncio.CancelledError:
        print("🛑 Consumer task execution cancelled directly.")

# async def init_kafka_consumer():
#     """Starts the Kafka client and schedules the background polling task."""
#     consumer = AIOKafkaConsumer(
#         settings.KAFKA_TOPIC,
#         bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
#         group_id=settings.KAFKA_CONSUMER_GROUP_ID,
#         auto_offset_reset="earliest",
#         enable_auto_commit=False
#     )
#     await consumer.start()
    
#     kafka_consumer_resources["consumer"] = consumer
#     kafka_consumer_resources["running"] = True
    
#     # Schedule the polling loop task inside FastAPI's running async environment
#     kafka_consumer_resources["task"] = asyncio.create_task(_message_polling_loop())


async def init_kafka_consumer():
    """Initializes and tests the consumer group binding safely with correct async syntax."""
    # 1. 🚨 DEFENSIVE RETRY LOOP: Give KRaft metadata time to initialize
    
    # Run a temporary client check without group tracking overhead
    test_consumer = AIOKafkaConsumer(
        settings.KAFKA_CONSUME_TOPIC,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS
    )
    
    for attempt in range(1, 6):
        try:
            await test_consumer.start()
            # 🛠️ FIXED: Removed 'await' here. partitions_for_topic is a regular function!
            partitions = test_consumer.partitions_for_topic(settings.KAFKA_CONSUME_TOPIC)
            await test_consumer.stop()
            break
        except Exception as check_err:
            await test_consumer.stop()
            if attempt == 5:
                raise check_err
            await asyncio.sleep(3)

    # 2. Start the real consumer configuration with the Group ID tracking map
    consumer = AIOKafkaConsumer(
        settings.KAFKA_CONSUME_TOPIC,
        bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
        group_id=settings.KAFKA_CONSUMER_GROUP_ID,
        auto_offset_reset="earliest",
        enable_auto_commit=False
    )
    
    try:
        await consumer.start()
        
        kafka_consumer_resources["consumer"] = consumer
        kafka_consumer_resources["running"] = True
        
        # 🚀 Now schedule the actual background worker execution loops task safely
        kafka_consumer_resources["task"] = asyncio.create_task(_message_polling_loop())
        
    except Exception as connection_error:
        await consumer.stop()
        raise connection_error

async def close_kafka_consumer():
    """Gracefully winds down the background worker and terminates broker connection."""
    print("🔌 Stopping Kafka Consumer worker background threads...")
    kafka_consumer_resources["running"] = False
    
    task = kafka_consumer_resources.get("task")
    if task:
        try:
            await asyncio.wait_for(task, timeout=5.0)
        except asyncio.TimeoutError:
            print("⏳ Consumer loop hung during cleanup. Requesting hard cancellation.")
            task.cancel()
            
    consumer = kafka_consumer_resources.get("consumer")
    if consumer:
        await consumer.stop()
    print("✅ Kafka Consumer context fully closed.")