import requests
from typing import Optional, Callable
import logging
import time

from src.model.dto import StatusResponse, ReplicaRequest
from src.config import (
    AutoScalerConfig, HTTP_OK, HTTP_NO_CONTENT, HTTP_BAD_REQUEST,
    HTTP_INTERNAL_SERVER_ERROR
)


logger = logging.getLogger(__name__)


class AutoScalerClient:
    def __init__(self, config: Optional[AutoScalerConfig] = None):
        self.config = config or AutoScalerConfig()
        self.base_url = self.config.scaleit_base_url
        self.session = requests.Session()
        self.session.headers.update({
            'Accept': 'application/json',
            'Content-Type': 'application/json'
        })
    
    def get_status(self) -> Optional[StatusResponse]:
        url = f"{self.base_url}/app/status"

        response = self._execute_with_retry(
            lambda: self.session.get(url),
            "getting status"
        )

        if response and response.status_code == HTTP_OK:
            data = response.json()
            return StatusResponse.from_dict(data)

        logger.error(f"Failed to get status after {self.config.max_retries} attempts")
        logger.warning("Assuming 100% CPU due to server errors")
        return self._create_fallback_status()
    
    def update_replicas(self, replica_count: int) -> bool:
        if replica_count < 1:
            logger.error(f"Invalid replica count: {replica_count} (must be >= 1)")
            return False

        url = f"{self.base_url}/app/replicas"
        request = ReplicaRequest(replicas=replica_count)

        response = self._execute_with_retry(
            lambda: self.session.put(url, json=request.to_dict()),
            f"updating replicas to {replica_count}"
        )

        if response:
            if response.status_code in (HTTP_OK, HTTP_NO_CONTENT):
                logger.info(f"Successfully updated replicas to {replica_count}")
                return True
            elif response.status_code == HTTP_BAD_REQUEST:
                logger.error(f"Bad request: invalid replica count {replica_count}")
                return False

        logger.error(f"Failed to update replicas to {replica_count} after {self.config.max_retries} attempts")
        return False
    
    def close(self):
        self.session.close()

    def _execute_with_retry(self, request_func: Callable, operation_description: str):
        for attempt in range(self.config.max_retries):
            try:
                response = request_func()

                if response.status_code == HTTP_INTERNAL_SERVER_ERROR:
                    logger.warning(f"Server error (HTTP 500) {operation_description} on attempt {attempt + 1}/{self.config.max_retries}")
                elif response.status_code not in (HTTP_OK, HTTP_NO_CONTENT, HTTP_BAD_REQUEST):
                    logger.warning(f"Failed {operation_description}: HTTP {response.status_code}")
                else:
                    return response

            except requests.exceptions.RequestException as e:
                logger.warning(f"Request error {operation_description} on attempt {attempt + 1}/{self.config.max_retries}: {e}")

            if attempt < self.config.max_retries - 1:
                time.sleep(self.config.retry_delay_seconds)

        return None

    def _create_fallback_status(self) -> StatusResponse:
        return StatusResponse(
            replicas=1,
            cpu_high_priority=1.0,
            memory_high_priority=None
        )
