CREATE EXTENSION IF NOT EXISTS timescaledb;

CREATE TABLE telemetry (
    time        TIMESTAMPTZ       NOT NULL,
    tag_id      TEXT              NOT NULL,
    value       DOUBLE PRECISION,
    quality     TEXT              NOT NULL DEFAULT 'GOOD'
);

SELECT create_hypertable('telemetry', 'time');

CREATE INDEX idx_telemetry_tag_time
    ON telemetry (tag_id, time DESC);