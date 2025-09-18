from dataclasses import dataclass

# PID Controller constants
DEFAULT_PID_KP = 8.0
DEFAULT_PID_KI = 0.2
DEFAULT_PID_KD = 2.0
DEFAULT_PID_OUTPUT_LIMITS = (-3, 5)
DEFAULT_PID_INTEGRAL_LIMIT = 5.0
PID_ERROR_HISTORY_SIZE = 10

# CPU processing constants
CRITICAL_CPU_THRESHOLD = 0.95
CRITICAL_CPU_ADJUSTMENT_FACTOR = 0.9

# Scaling constraint constants
MAX_SCALE_DOWN_PERCENTAGE = 0.3
MAX_SCALE_UP_PERCENTAGE = 0.5
INTEGRAL_RESET_FACTOR = 0.5

# HTTP status codes
HTTP_OK = 200
HTTP_NO_CONTENT = 204
HTTP_BAD_REQUEST = 400
HTTP_INTERNAL_SERVER_ERROR = 500

# Threading constants
JOIN_TIMEOUT_SECONDS = 10


@dataclass
class AutoScalerConfig:
    target_cpu: float = 0.80
    
    scaleit_host: str = "localhost"
    scaleit_port: int = 8123
    
    data_collection_interval_seconds: float = 1.0
    scaling_decision_interval_seconds: float = 10.0
    
    min_replicas: int = 1
    max_replicas: int = 100
    
    max_retries: int = 3
    retry_delay_seconds: float = 1.0

    cpu_history_size: int = 100

    @property
    def scaleit_base_url(self) -> str:
        return f"http://{self.scaleit_host}:{self.scaleit_port}"
    
