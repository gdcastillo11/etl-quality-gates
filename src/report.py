"""Print a Markdown summary of recent runs and quarantined rows."""
import psycopg

from src.db import connect

RUNS = """
    SELECT r.run_id, b.file_name, r.status, r.rows_read, r.rows_loaded,
           r.rows_unchanged, r.rows_quarantined, r.duration_ms
    FROM pipeline_runs r
    JOIN batches b USING (batch_id)
    ORDER BY r.run_id DESC
    LIMIT 10
"""
REASONS = "SELECT reason_code, row_count FROM quarantine_by_reason ORDER BY reason_code"


def markdown_table(conn: psycopg.Connection, query: str) -> str:
    cursor = conn.execute(query)
    header = [column.name for column in cursor.description]
    rows = [header, ["---"] * len(header)]
    rows += [["-" if value is None else str(value) for value in record] for record in cursor]
    return "\n".join("| " + " | ".join(row) + " |" for row in rows)


if __name__ == "__main__":  # python -m src.report
    with connect() as conn:
        print("## Recent runs\n")
        print(markdown_table(conn, RUNS))
        print("\n## Quarantined rows by reason\n")
        print(markdown_table(conn, REASONS))
