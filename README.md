# SensorsHandler

A real-time sensor-data platform built on an event-driven microservice
architecture. It ingests high-volume sensor readings, persists and aggregates
them, and detects anomalies using **two complementary approaches running side by
side** — a fast statistical z-score detector and a learned LSTM-autoencoder
detector — all surfaced through a React dashboard.

The system integrates Kafka, PostgreSQL, and Redis to query large volumes of
sensor data in real time with minimal latency.

## Architecture

```mermaid
flowchart LR
    gen[data-generator]
    kafka{{Kafka}}
    analyser[data-analyser]
    store[data-store]
    zscore[anomaly-detection<br/>z-score]
    lstm[lstm-anomaly<br/>LSTM autoencoder]
    pg[(PostgreSQL)]
    redis[(Redis)]
    ui[frontend]

    gen -->|data-temperature/voltage/power| kafka
    kafka --> analyser --> pg
    pg -->|Debezium CDC| kafka --> store --> redis
    kafka --> zscore -->|anomaly-detected| kafka
    kafka --> lstm -->|anomaly-detected-ml| kafka
    store --> ui
```

Sensor readings flow from the generator onto Kafka. The analyser persists them to
PostgreSQL; Debezium streams DB changes back onto Kafka so the store service keeps
a hot Redis cache of aggregated summaries. Independently, the two anomaly services
consume the same readings and publish detections to their own output topics.

## Microservices

| Service | Stack | Responsibility |
|---|---|---|
| **data-generator-microservice** | Java 17 · Spring Boot · Maven | Generates sensor readings and publishes them to Kafka (`data-temperature/voltage/power`). |
| **data-analyser-microservice** | Java 17 · Spring Boot · Maven | Consumes readings from Kafka and stores them in PostgreSQL. |
| **data-store-microservice** | Java 17 · Spring Boot · Maven | Serves aggregated summaries (min/max/avg/sum) from a Redis cache for fast retrieval under load. |
| **anomaly-detection-microservice** | Java 21 · Spring Boot · Gradle | Statistical anomaly detection: rolling **z-score** (window 20, threshold 2.5) per sensor/type, backed by Redis; publishes to `anomaly-detected`. |
| **lstm-anomaly-microservice** | Python · PyTorch | Learned anomaly detection: an **LSTM autoencoder** per sensor stream flags readings it can't reconstruct; publishes to `anomaly-detected-ml`. See its [README](lstm-anomaly-microservice/README.md). |
| **frontend** | React 19 · TypeScript · Vite · MUI | Dashboard for sensor summaries and anomaly visualisation (React Query + Recharts). |

Debezium listens for changes in PostgreSQL and updates Kafka, ensuring the store
service always has the most up-to-date data in Redis.

## Anomaly detection — two approaches

The platform deliberately runs **two independent detectors** on the same stream so
they can be compared:

- **Statistical (z-score)** — `anomaly-detection-microservice`. Maintains a rolling
  window of the last 20 readings per `(sensorId, measurementType)` in Redis and
  flags any reading more than 2.5 standard deviations from the window mean. Fast,
  interpretable, no training. Emits `AnomalyEvent` (z-score, mean, std-dev) to
  `anomaly-detected`.
- **Learned (LSTM autoencoder)** — `lstm-anomaly-microservice`. Trains a per-stream
  autoencoder on normal behaviour and flags readings with high reconstruction
  error against a data-calibrated threshold. Captures temporal patterns a fixed
  rule can't. Emits to `anomaly-detected-ml`.

They never call each other and publish to separate topics.

## Technologies Used

- **Backend**: Spring Boot, Lombok, MapStruct, Reactor / Reactor Kafka
- **Machine Learning**: Python, PyTorch, NumPy
- **Frontend**: React, TypeScript, Vite, MUI, TanStack React Query, Recharts
- **Database**: PostgreSQL, Redis
- **Messaging**: Kafka, Zookeeper, Debezium
- **Containerization**: Docker, docker-compose
- **Build / Other**: Maven, Gradle, Gson, Liquibase

## Message schema

Sensor readings on the `data-*` topics share one JSON shape:

```json
{
    "sensorId": 10,
    "timestamp": "2025-02-08T16:16:27",
    "measurement": 18.5,
    "measurementType": "VOLTAGE"
}
```

`measurementType` is one of `TEMPERATURE`, `VOLTAGE`, `POWER`.

## API Documentation

### Generator Microservice

- **POST** `/send`: Sends a sensor reading to Kafka.
    - **Request body**:
    ```json
    {
        "sensorId": 10,
        "timestamp": "2025-02-08T16:16:27",
        "measurement": 18.5,
        "measurementType": "VOLTAGE"
    }
    ```
    - **Response**: HTTP 200 OK if data is sent successfully.

- **POST** `/test/send`: Streams generated test data at a fixed interval.
    - **Request body**:
    ```json
    {
        "delayInSeconds": 5,
        "measurementTypes": ["POWER", "VOLTAGE", "TEMPERATURE"]
    }
    ```
    - **Response**: HTTP 200 OK if test data is sent successfully.

### Store Microservice

- **GET** `/summary/{sensorId}`: Retrieves an aggregated sensor data summary.
    - **Path Variable**: `sensorId` (ID of the sensor)
    - **Request parameters**:
        - `mt` (optional): measurement types (e.g. `VOLTAGE`, `TEMPERATURE`)
        - `st` (optional): summary types (e.g. `sum`, `avg`)
    - **Response**: JSON summary of the requested sensor data.

## Getting started

### Prerequisites

- Java 17 (generator, analyser, store) and Java 21 (anomaly-detection)
- Python 3.x with PyTorch (lstm-anomaly) — see its [README](lstm-anomaly-microservice/README.md)
- Node.js (frontend)
- Docker & docker-compose (Kafka, PostgreSQL, Redis, Zookeeper, Debezium)

### Running the services

The Java services are Spring Boot apps (`./mvnw spring-boot:run` or `./gradlew
bootRun` for anomaly-detection). The Python service and frontend each have their
own run instructions in their directories. Bring up Kafka, PostgreSQL, and Redis
via docker-compose first.
