-- One row per bridge, hour, direction, vehicle class and payment type, exactly
-- as published. `source_timestamp` is kept for reference only: the preliminary
-- file writes it in UTC and the reconciled file in New York time, so joining on
-- it shifts every hour by 4 or 5. Join on crossing_date and crossing_hour.

CREATE TABLE IF NOT EXISTS preliminary (
    crossing_date    DATE     NOT NULL,
    crossing_hour    TINYINT  NOT NULL,
    facility_id      TINYINT  NOT NULL,
    facility         VARCHAR  NOT NULL,
    direction        VARCHAR  NOT NULL,
    vehicle_class    TINYINT  NOT NULL,
    payment_method   VARCHAR  NOT NULL,
    crossings        INTEGER  NOT NULL,
    source_timestamp TIMESTAMP
);

CREATE TABLE IF NOT EXISTS reconciled (
    crossing_date    DATE     NOT NULL,
    crossing_hour    TINYINT  NOT NULL,
    facility_id      TINYINT  NOT NULL,
    facility         VARCHAR  NOT NULL,
    direction        VARCHAR  NOT NULL,
    vehicle_class    TINYINT  NOT NULL,
    payment_method   VARCHAR  NOT NULL,
    transaction_type VARCHAR  NOT NULL,
    crossings        INTEGER  NOT NULL,
    revenue          DECIMAL(12, 2) NOT NULL,
    source_timestamp TIMESTAMP
);

-- Which days are loaded, so a stopped load can pick up where it left off.
CREATE TABLE IF NOT EXISTS loads (
    dataset   VARCHAR   NOT NULL,
    day       DATE      NOT NULL,
    row_count INTEGER   NOT NULL,
    crossings BIGINT    NOT NULL,
    loaded_at TIMESTAMP NOT NULL DEFAULT current_timestamp,
    PRIMARY KEY (dataset, day)
);
