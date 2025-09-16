import requests
from typing import Optional
import logging
import time

from src.model.dto import StatusResponse, ReplicaRequest
from src.config import AutoScalerConfig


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
        
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.get(url)
                
                if response.status_code == 200:
                    data = response.json()
                    return StatusResponse.from_dict(data)
                elif response.status_code == 500:
                    logger.warning(f"Server error (HTTP 500) on attempt {attempt + 1}")
                else:
                    logger.warning(f"Failed to get status: HTTP {response.status_code}")
                    
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request error on attempt {attempt + 1}: {e}")
            
            if attempt < self.config.max_retries - 1:
                time.sleep(self.config.retry_delay_seconds)
        
        logger.error(f"Failed to get status after {self.config.max_retries} attempts")
        return None
    
    def update_replicas(self, nb: int) -> bool:
        if nb < 1:
            logger.error(f"Invalid replica count: {nb} (must be >= 1)")
            return False
        
        url = f"{self.base_url}/app/replicas"
        request = ReplicaRequest(replicas=nb)
        
        for attempt in range(self.config.max_retries):
            try:
                response = self.session.put(url, json=request.to_dict())
                
                if response.status_code in (200, 204):
                    logger.info(f"Successfully updated replicas to {nb}")
                    return True
                elif response.status_code == 400:
                    logger.error(f"Bad request: invalid replica count {nb}")
                    return False
                elif response.status_code == 500:
                    logger.warning(f"Server error (HTTP 500) on attempt {attempt + 1}")
                else:
                    logger.warning(f"Failed to update replicas: HTTP {response.status_code}")
                    
            except requests.exceptions.RequestException as e:
                logger.warning(f"Request error on attempt {attempt + 1}: {e}")
            
            if attempt < self.config.max_retries - 1:
                time.sleep(self.config.retry_delay_seconds)
        
        logger.error(f"Failed to update replicas after {self.config.max_retries} attempts")
        return False
    
    def close(self):
        self.session.close()
