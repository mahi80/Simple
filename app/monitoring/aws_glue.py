"""Read-only AWS Glue job-run telemetry for the operations dashboard."""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Any

import boto3
from botocore.exceptions import BotoCoreError, ClientError


class GlueJobMonitor:
    def __init__(self, region_name: str, job_names: dict[str, str]):
        self.region_name = region_name
        self.job_names = job_names

    def _get_job_runs(self, job_name: str) -> list[dict[str, Any]]:
        client = boto3.client("glue", region_name=self.region_name)
        response = client.get_job_runs(JobName=job_name, MaxResults=10)
        runs = []
        for item in response.get("JobRuns", []):
            started = item.get("StartedOn")
            completed = item.get("CompletedOn")
            runs.append(
                {
                    "run_id": item.get("Id"),
                    "state": item.get("JobRunState", "UNKNOWN"),
                    "started_at": started.isoformat() if isinstance(started, datetime) else None,
                    "completed_at": completed.isoformat() if isinstance(completed, datetime) else None,
                    "execution_seconds": item.get("ExecutionTime"),
                    "error_message": item.get("ErrorMessage"),
                    "worker_type": item.get("WorkerType"),
                    "number_of_workers": item.get("NumberOfWorkers"),
                }
            )
        return runs

    async def get_status(self) -> dict[str, Any]:
        results: dict[str, Any] = {}
        for stage, job_name in self.job_names.items():
            if not job_name:
                results[stage] = {"configured": False, "job_name": None, "runs": []}
                continue
            try:
                runs = await asyncio.to_thread(self._get_job_runs, job_name)
                results[stage] = {
                    "configured": True,
                    "job_name": job_name,
                    "runs": runs,
                }
            except (BotoCoreError, ClientError) as exc:
                results[stage] = {
                    "configured": True,
                    "job_name": job_name,
                    "error": str(exc),
                    "runs": [],
                }
        return {"region": self.region_name, "stages": results}
