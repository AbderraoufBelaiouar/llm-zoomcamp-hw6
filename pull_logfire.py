from dotenv import load_dotenv
load_dotenv()

import os
from datetime import datetime, timezone
import json

import duckdb
from logfire.query_client import LogfireQueryClient


SQL = """
SELECT
    span_name,
    message,
    start_timestamp,
    end_timestamp,
    duration,
    trace_id,
    span_id,
    parent_span_id,
    kind,
    level,
    attributes,
    otel_scope_name,
    service_name,
    project_id
FROM records
WHERE otel_scope_name = 'pydantic-ai'
ORDER BY start_timestamp
"""


def flatten_attributes(attributes: dict | None) -> dict:
    if not attributes:
        return {}
    flat = {}
    for k, v in attributes.items():
        if isinstance(v, (str, int, float, bool)) or v is None:
            flat[k] = v
        elif isinstance(v, list | dict):
            flat[k] = json.dumps(v)
    return flat


def main():
    read_token = os.getenv('LOGFIRE_READ_TOKEN')
    if not read_token:
        raise RuntimeError('LOGFIRE_READ_TOKEN not set in .env')

    with LogfireQueryClient(read_token=read_token) as client:
        result = client.query_json_rows(
            sql=SQL,
            min_timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        )

    rows = result['rows']
    print(f'Pulled {len(rows)} records from Logfire')

    conn = duckdb.connect('logfire_data.duckdb')
    conn.execute("""
        CREATE TABLE IF NOT EXISTS spans (
            span_name VARCHAR,
            message VARCHAR,
            start_timestamp TIMESTAMP,
            end_timestamp TIMESTAMP,
            duration DOUBLE,
            trace_id VARCHAR,
            span_id VARCHAR,
            parent_span_id VARCHAR,
            kind VARCHAR,
            level INTEGER,
            agent_name VARCHAR,
            operation_name VARCHAR,
            model_name VARCHAR,
            provider_name VARCHAR,
            input_tokens INTEGER,
            output_tokens INTEGER,
            total_cost DOUBLE,
            otel_scope_name VARCHAR,
            service_name VARCHAR,
            project_id VARCHAR
        )
    """)

    conn.execute("DELETE FROM spans")

    inserted = 0
    for row in rows:
        attrs = flatten_attributes(row.get('attributes'))
        conn.execute("""
            INSERT INTO spans VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
        """, [
            row.get('span_name'),
            row.get('message'),
            row.get('start_timestamp'),
            row.get('end_timestamp'),
            row.get('duration'),
            row.get('trace_id'),
            row.get('span_id'),
            row.get('parent_span_id'),
            row.get('kind'),
            row.get('level'),
            attrs.get('gen_ai.agent.name'),
            attrs.get('gen_ai.operation.name'),
            attrs.get('model_name'),
            attrs.get('gen_ai.provider.name'),
            attrs.get('gen_ai.usage.input_tokens'),
            attrs.get('gen_ai.usage.output_tokens'),
            attrs.get('operation.cost'),
            row.get('otel_scope_name'),
            row.get('service_name'),
            row.get('project_id'),
        ])
        inserted += 1

    print(f'Inserted {inserted} rows into DuckDB (logfire_data.duckdb)')

    count = conn.execute("SELECT COUNT(*) FROM spans").fetchone()[0]
    print(f'Total rows in spans table: {count}')

    conn.close()


if __name__ == '__main__':
    main()
