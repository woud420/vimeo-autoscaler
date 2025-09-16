from dataclasses import dataclass
from typing import Optional


@dataclass
class StatusResponse:
    """Response from /app/status endpoint"""
    cpu_high_priority: float
    replicas: int
    
    @classmethod
    def from_dict(cls, data: dict) -> 'StatusResponse':
        """Create StatusResponse from API response dict"""
        return cls(
            cpu_high_priority=data.get('cpu', {}).get('highPriority', 0.0),
            replicas=data.get('replicas', 1)
        )


@dataclass
class ReplicaRequest:
    """Request body for /app/replicas endpoint"""
    replicas: int
    
    def to_dict(self) -> dict:
        """Convert to dict for JSON serialization"""
        return {'replicas': self.replicas}