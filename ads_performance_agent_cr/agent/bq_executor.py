"""Module for executing BigQuery queries."""

import threading
from absl import logging
from google.cloud import bigquery
import google.auth
import models
import env


class BigQueryExecutor:
  """Executes BigQuery SQL queries."""
  _local = threading.local()

  def __init__(self, project: str = None):
    if project is None:
      project = env.BQ_PROJECT_ID
    self.project = project

  @property
  def client(self):
    if not hasattr(self._local, 'client'):
      credentials, auth_project = google.auth.default(
          scopes=[
              "https://www.googleapis.com/auth/cloud-platform",
              "https://www.googleapis.com/auth/drive",
          ]
      )
      target_project = self.project or auth_project
      self._local.client = bigquery.Client(project=target_project, credentials=credentials)
    return self._local.client

  def execute(self, sql: str, parameters: list = None) -> models.QueryResult:
    """Executes a SQL query and returns the result."""
    print(
        f"\n--- DEBUG: BigQuery SQL Query ---\n{sql}\n---------------------------\n",
        flush=True
    )
    if parameters:
        print(f"--- DEBUG: Parameters ---\n{parameters}\n---------------------------\n", flush=True)
    import sys
    sys.stdout.flush()
    logging.info("Executing BigQuery SQL query: %s", sql)

    try:
        job_config = None
        if parameters:
            job_config = bigquery.QueryJobConfig(query_parameters=parameters)
            
        query_job = self.client.query(sql, job_config=job_config)
        results = query_job.result()

        columns = [field.name for field in results.schema]
        rows = []
        for row in results:
            rows.append([str(row[col]) for col in columns])

        logging.info("Query returned %d rows", len(rows))
        return models.QueryResult(columns=columns, rows=rows)

    except Exception as e:
        logging.error("BigQuery execution failed: %s", e)
        raise
