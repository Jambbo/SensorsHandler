from datetime import datetime

from app.kafka.producer import AnomalyProducer


class StubSender:
    """Stands in for a kafka-python KafkaProducer: records every send() call."""
    def __init__(self):
        self.sent = []

    def send(self, topic, value, key=None):
        self.sent.append({"topic": topic, "value": value, "key": key})


def _reading(sensor_id=1, mtype="TEMPERATURE", measurement=99.0):
    return {
        "sensorId": sensor_id,
        "timestamp": "2026-06-08T10:00:00",
        "measurement": measurement,
        "measurementType": mtype,
    }


def test_publishes_to_the_configured_topic():
    sender = StubSender()
    producer = AnomalyProducer(sender, topic="anomaly-detected-ml")

    producer.publish(_reading())

    assert len(sender.sent) == 1
    assert sender.sent[0]["topic"] == "anomaly-detected-ml"


def test_payload_preserves_the_original_reading_fields():
    sender = StubSender()
    producer = AnomalyProducer(sender, "anomaly-detected-ml")

    producer.publish(_reading(sensor_id=7, mtype="VOLTAGE", measurement=500.0))

    payload = sender.sent[0]["value"]
    assert payload["sensorId"] == 7
    assert payload["measurementType"] == "VOLTAGE"
    assert payload["measurement"] == 500.0
    assert payload["timestamp"] == "2026-06-08T10:00:00"


def test_payload_is_enriched_with_detector_and_detected_at():
    sender = StubSender()
    producer = AnomalyProducer(sender, "anomaly-detected-ml")

    producer.publish(_reading())

    payload = sender.sent[0]["value"]
    assert payload["detector"] == "lstm-autoencoder"
    # detectedAt must be a parseable ISO-8601 string, not a datetime object
    datetime.fromisoformat(payload["detectedAt"])


def test_message_is_keyed_by_sensor_id():
    sender = StubSender()
    producer = AnomalyProducer(sender, "anomaly-detected-ml")

    producer.publish(_reading(sensor_id=42))

    assert sender.sent[0]["key"] == 42


def test_does_not_mutate_the_input_reading():
    sender = StubSender()
    producer = AnomalyProducer(sender, "anomaly-detected-ml")
    reading = _reading()

    producer.publish(reading)

    # enrichment goes into a fresh dict; the caller's reading stays untouched
    assert "detector" not in reading
    assert "detectedAt" not in reading
