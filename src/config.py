from dataclasses import dataclass


@dataclass
class AutoScalerConfig:
    """Configuration for the AutoScaler service"""
    
    # Target CPU utilization (0.0 to 1.0)
    target_cpu: float = 0.80
    
    scaleit_host: str = "localhost"
    scaleit_port: int = 8123
    
    poll_interval_seconds: float = 5.0
    
    min_replicas: int = 1
    max_replicas: int = 100
    
    max_retries: int = 3
    retry_delay_seconds: float = 1.0

    cpu_history_size: int = 10  # Number of CPU samples to average for smoothing

    @property
    def scaleit_base_url(self) -> str:
        return f"http://{self.scaleit_host}:{self.scaleit_port}"
    
