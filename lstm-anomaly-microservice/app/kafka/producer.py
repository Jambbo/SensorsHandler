from datetime import datetime


class AnomalyProducer:

    def __init__(self, sender, topic):
        self.sender = sender
        self.topic = topic

    def publish(self, reading):
        payload = {
            **reading,
            "detector": "lstm-autoencoder",
            "detectedAt": datetime.now().isoformat(),
        }
        self.sender.send(self.topic, payload, key=reading["sensorId"])