class AnomalyConsumer:

    def __init__(self, source, manager, producer):
        self.source = source
        self.manager = manager
        self.producer = producer

    def run(self) -> None:
        for message in self.source:
            reading = message.value # dict: {"sensorId", "measurement", ...}

            sensor_id = reading["sensorId"]
            measurement_type = reading["measurementType"]
            value = reading["measurement"]

            verdict = self.manager.add(sensor_id, measurement_type, value)

            if verdict:
                self.producer.publish(reading)
