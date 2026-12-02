"""Optional Kafka ingestion (slide 6 'Real-time Data Streaming').
Enabled when KAFKA_BOOTSTRAP is set, e.g. localhost:29092. Topic: KAFKA_TOPIC (default canal.readings)."""
import json
import os
import threading
import time


def start(process):
    bootstrap = os.getenv("KAFKA_BOOTSTRAP")
    if not bootstrap:
        return None

    def run():
        from kafka import KafkaConsumer
        topic = os.getenv("KAFKA_TOPIC", "canal.readings")
        while True:
            try:
                consumer = KafkaConsumer(topic, bootstrap_servers=bootstrap, group_id="canal-backend",
                                         value_deserializer=lambda b: json.loads(b.decode()),
                                         auto_offset_reset="latest")
                print(f"Kafka consumer connected: {bootstrap} / {topic}")
                for msg in consumer:
                    try:
                        process(msg.value)
                    except Exception as e:
                        print("bad message skipped:", e)
            except Exception as e:
                print("Kafka unavailable, retrying in 5 s:", e)
                time.sleep(5)

    t = threading.Thread(target=run, daemon=True)
    t.start()
    return t
