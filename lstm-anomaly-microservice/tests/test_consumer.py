from app.kafka.consumer import AnomalyConsumer


class FakeMessage:
    """Stands in for a Kafka ConsumerRecord: all the consumer touches is .value."""
    def __init__(self, value):
        self.value = value


class StubManager:
    """Records every routed call and returns scripted verdicts in order."""
    def __init__(self, verdicts=None):
        self.calls = []
        self._verdicts = list(verdicts) if verdicts is not None else []

    def add(self, sensor_id, measurement_type, value):
        self.calls.append((sensor_id, measurement_type, value))
        return self._verdicts.pop(0) if self._verdicts else None


class StubProducer:
    def __init__(self):
        self.published = []

    def publish(self, reading):
        self.published.append(reading)


def _reading(sensor_id, mtype, measurement):
    return {
        "sensorId": sensor_id,
        "timestamp": "2026-06-08T10:00:00",
        "measurement": measurement,
        "measurementType": mtype,
    }


def test_routes_every_message_to_the_manager():
    source = [
        FakeMessage(_reading(1, "TEMPERATURE", 21.0)),
        FakeMessage(_reading(2, "VOLTAGE", 230.0)),
    ]
    manager = StubManager()  # all verdicts default to None
    consumer = AnomalyConsumer(source, manager, StubProducer())

    consumer.run()

    assert manager.calls == [
        (1, "TEMPERATURE", 21.0),
        (2, "VOLTAGE", 230.0),
    ]


def test_extracts_the_three_fields_in_the_right_order():
    source = [FakeMessage(_reading(42, "POWER", 1400.5))]
    manager = StubManager()
    consumer = AnomalyConsumer(source, manager, StubProducer())

    consumer.run()

    # (sensor_id, measurement_type, value) -- NOT the topic, NOT the timestamp
    assert manager.calls == [(42, "POWER", 1400.5)]


def test_publishes_only_on_true_verdict():
    source = [
        FakeMessage(_reading(1, "TEMPERATURE", 21.0)),  # None  -> warming up
        FakeMessage(_reading(1, "TEMPERATURE", 21.1)),  # False -> normal
        FakeMessage(_reading(1, "TEMPERATURE", 99.0)),  # True  -> anomaly
    ]
    manager = StubManager(verdicts=[None, False, True])
    producer = StubProducer()
    consumer = AnomalyConsumer(source, manager, producer)

    consumer.run()

    assert len(producer.published) == 1
    assert producer.published[0]["measurement"] == 99.0


def test_publishes_the_reading_dict_not_the_raw_message():
    anomalous = _reading(7, "VOLTAGE", 500.0)
    source = [FakeMessage(anomalous)]
    producer = StubProducer()
    consumer = AnomalyConsumer(source, StubManager(verdicts=[True]), producer)

    consumer.run()

    published = producer.published[0]
    assert published == anomalous              # the domain dict...
    assert not isinstance(published, FakeMessage)  # ...not the Kafka envelope


def test_no_anomalies_means_no_publishing():
    source = [
        FakeMessage(_reading(1, "TEMPERATURE", 21.0)),
        FakeMessage(_reading(1, "TEMPERATURE", 21.1)),
    ]
    producer = StubProducer()
    consumer = AnomalyConsumer(source, StubManager(verdicts=[None, False]), producer)

    consumer.run()

    assert producer.published == []
