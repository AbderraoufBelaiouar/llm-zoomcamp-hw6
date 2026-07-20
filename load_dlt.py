from dotenv import load_dotenv
load_dotenv()

import os
from datetime import datetime, timezone

import dlt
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


def logfire_spans():
    read_token = os.getenv('LOGFIRE_READ_TOKEN')
    with LogfireQueryClient(read_token=read_token) as client:
        result = client.query_json_rows(
            sql=SQL,
            min_timestamp=datetime(2026, 7, 1, tzinfo=timezone.utc),
        )
    yield from result['rows']


def main():
    pipeline = dlt.pipeline(
        pipeline_name='logfire_to_duckdb',
        destination='duckdb',
        dataset_name='agent_traces',
    )

    info = pipeline.run(
        logfire_spans(),
        table_name='spans',
        write_disposition='replace',
    )
    print(info)

    with pipeline.sql_client() as client:
        rows = client.execute_sql(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'agent_traces' ORDER BY table_name"
        )
        tables = [row[0] for row in rows]
        print(f'\nTables in agent_traces schema ({len(tables)}):')
        for t in tables:
            print(f'  - {t}')


if __name__ == '__main__':
    main()
