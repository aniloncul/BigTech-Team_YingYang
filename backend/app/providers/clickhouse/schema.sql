CREATE DATABASE IF NOT EXISTS lifeline_telemetry;

CREATE TABLE IF NOT EXISTS lifeline_telemetry.spans
(
    call_id String,
    turn_id String,
    user_hash LowCardinality(String),
    stage LowCardinality(String),
    start_ms Float64,
    end_ms Float64,
    duration_ms Float64,
    provider LowCardinality(String),
    status LowCardinality(String),
    metadata_json String DEFAULT '{}',
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, turn_id, created_at);

CREATE TABLE IF NOT EXISTS lifeline_telemetry.turn_summary
(
    call_id String,
    turn_id String,
    turn_index UInt32,
    user_hash LowCardinality(String),
    language LowCardinality(String),
    endpoint_ms Float64,
    stt_ms Float64,
    llm_ttft_ms Float64,
    thinking_ms Float64,
    tts_ttfb_ms Float64,
    total_turn_ms Float64,
    speculative_triggered Bool,
    speculative_hit Bool,
    speculative_aborted Bool,
    speculative_saved_ms Float64,
    barge_in_occurred Bool,
    barge_in_clear_ack_ms Float64,
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, turn_index, created_at);

CREATE TABLE IF NOT EXISTS lifeline_telemetry.llm_requests
(
    call_id String,
    turn_id String,
    user_hash LowCardinality(String),
    model LowCardinality(String),
    provider LowCardinality(String),
    thinking_budget Int32,
    ttft_ms Float64,
    thinking_ms Float64,
    total_ms Float64,
    input_tokens UInt32,
    cached_tokens UInt32,
    output_tokens UInt32,
    thoughts_tokens UInt32,
    tool_called LowCardinality(String),
    status LowCardinality(String),
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, created_at);

CREATE TABLE IF NOT EXISTS lifeline_telemetry.tts_requests
(
    call_id String,
    turn_id String,
    user_hash LowCardinality(String),
    provider LowCardinality(String),
    voice_id LowCardinality(String),
    language LowCardinality(String),
    sample_rate UInt32,
    ttfb_ms Float64,
    total_ms Float64,
    characters UInt32,
    audio_bytes UInt64,
    audio_ms Float64,
    chunks_count UInt32,
    flushes_count UInt32,
    status LowCardinality(String),
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, created_at);

CREATE TABLE IF NOT EXISTS lifeline_telemetry.stt_sessions
(
    call_id String,
    user_hash LowCardinality(String),
    provider LowCardinality(String),
    language LowCardinality(String),
    sample_rate UInt32,
    frames_sent UInt64,
    audio_ms Float64,
    vad_events_count UInt32,
    partials_count UInt32,
    finals_count UInt32,
    avg_vad_step_ms Float64,
    status LowCardinality(String),
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, created_at);

CREATE TABLE IF NOT EXISTS lifeline_telemetry.transcript_turns
(
    call_id String,
    turn_id String,
    turn_index UInt32,
    user_hash LowCardinality(String),
    speaker LowCardinality(String),
    language LowCardinality(String),
    text String CODEC(ZSTD(3)),
    clipped_by_barge_in Bool,
    played_ms Float64,
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, turn_index, created_at)
TTL toDateTime(created_at) + INTERVAL 30 DAY;

CREATE TABLE IF NOT EXISTS lifeline_telemetry.call_summary
(
    call_id String,
    user_hash LowCardinality(String),
    persona_id LowCardinality(String),
    scenario_id LowCardinality(String),
    language LowCardinality(String),
    status LowCardinality(String),
    end_reason LowCardinality(String),
    duration_ms Float64,
    turns_count UInt32,
    greeting_ttfa_ms Float64,
    speculative_hits UInt32,
    speculative_aborts UInt32,
    barge_ins UInt32,
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, created_at);

CREATE TABLE IF NOT EXISTS lifeline_telemetry.call_events
(
    call_id String,
    user_hash LowCardinality(String),
    event_type LowCardinality(String),
    payload_json String CODEC(ZSTD(3)),
    created_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(created_at)
ORDER BY (user_hash, call_id, created_at);
