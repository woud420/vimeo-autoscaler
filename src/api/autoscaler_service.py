import logging
import threading
import time
from typing import Optional
import math
from collections import deque
import statistics

from src.client.autoscaler import AutoScalerClient
from src.config import AutoScalerConfig
from src.api.pid_controller import PIDController


logger = logging.getLogger(__name__)


class AutoScalerService:
    
    def __init__(self, config: Optional[AutoScalerConfig] = None):
        self.config = config or AutoScalerConfig()
        self.client = AutoScalerClient(self.config)
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()

        self.pid = PIDController(
            kp=8.0,   # Proportional gain
            ki=0.3,   # Integral gain
            kd=3.0,   # Derivative gain
            setpoint=self.config.target_cpu,
            output_limits=(-5, 5),  # Max replica change per iteration
            sample_time=self.config.poll_interval_seconds,
            integral_limit=10.0
        )
        # Moving average for CPU smoothing
        self.cpu_history = deque(maxlen=self.config.cpu_history_size)
        
    def start(self):
        with self._lock:
            if self._running:
                logger.warning("AutoScaler service is already running")
                return
            
            self._running = True
            self._thread = threading.Thread(target=self._run_loop, daemon=True)
            self._thread.start()
            logger.info(f"PID AutoScaler service started with target CPU: {self.config.target_cpu:.0%}")
            logger.info(f"PID Parameters: Kp={self.pid.kp}, Ki={self.pid.ki}, Kd={self.pid.kd}")
    
    def stop(self):
        with self._lock:
            if not self._running:
                logger.warning("AutoScaler service is not running")
                return
            
            logger.info("Stopping AutoScaler service...")
            self._running = False
        
        if self._thread:
            self._thread.join(timeout=10)
            self._thread = None
        
        self.client.close()
        logger.info("AutoScaler service stopped")
    
    def is_running(self) -> bool:
        with self._lock:
            return self._running
    
    def _run_loop(self):
        logger.info("AutoScaler control loop started")
        
        while self._running:
            try:
                self._check_and_scale()
            except Exception as e:
                logger.error(f"Error in autoscaler loop: {e}", exc_info=True)
            
            # Sleep for the poll interval
            time.sleep(self.config.poll_interval_seconds)
        
        logger.info("AutoScaler control loop ended")
    
    def _check_and_scale(self):
        # Get current status
        status = self.client.get_status()
        if not status:
            logger.warning("Failed to get status, skipping this iteration")
            return

        current_cpu = status.cpu_high_priority
        current_replicas = status.replicas

        # Add to CPU history for smoothing
        self.cpu_history.append(current_cpu)

        # Use moving average if we have enough samples
        if len(self.cpu_history) >= 2:
            smoothed_cpu = statistics.mean(self.cpu_history)
        else:
            smoothed_cpu = current_cpu

        new_replicas = self.pid.update(smoothed_cpu, current_replicas)
        new_replicas = max(self.config.min_replicas,
                          min(new_replicas, self.config.max_replicas))

        components = self.pid.get_components()
        logger.debug(f"PID: error={components['error']:.3f}, "
                    f"P={components['p_term']:.2f}, "
                    f"I={components['i_term']:.2f}, "
                    f"Total={components['total']:.2f}")

        if new_replicas != current_replicas:
            logger.info(f"PID scaling: {current_replicas} -> {new_replicas} replicas "
                       f"(CPU: {current_cpu:.2%}, Smoothed: {smoothed_cpu:.2%})")

            if self.client.update_replicas(new_replicas):
                logger.info(f"Successfully scaled to {new_replicas} replicas")
            else:
                logger.error(f"Failed to scale to {new_replicas} replicas")
                # Reset integral on failure to prevent windup
                self.pid._integral *= 0.5
        else:
            logger.debug(f"No scaling needed (CPU: {smoothed_cpu:.2%}, Target: {self.config.target_cpu:.2%})")
    
