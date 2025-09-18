import logging
import threading
import time
from typing import Optional
from collections import deque

from src.client.autoscaler import AutoScalerClient
from src.config import (
    AutoScalerConfig, DEFAULT_PID_KP, DEFAULT_PID_KI, DEFAULT_PID_KD,
    DEFAULT_PID_OUTPUT_LIMITS, DEFAULT_PID_INTEGRAL_LIMIT,
    CRITICAL_CPU_THRESHOLD, CRITICAL_CPU_ADJUSTMENT_FACTOR,
    MAX_SCALE_DOWN_PERCENTAGE, MAX_SCALE_UP_PERCENTAGE,
    INTEGRAL_RESET_FACTOR, JOIN_TIMEOUT_SECONDS
)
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
            kp=DEFAULT_PID_KP,
            ki=DEFAULT_PID_KI,
            kd=DEFAULT_PID_KD,
            setpoint=self.config.target_cpu,
            output_limits=DEFAULT_PID_OUTPUT_LIMITS,
            sample_time=self.config.scaling_decision_interval_seconds,
            integral_limit=DEFAULT_PID_INTEGRAL_LIMIT
        )
        self.cpu_history = deque(maxlen=self.config.cpu_history_size)
        self.last_known_replicas = 1
        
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
            self._thread.join(timeout=JOIN_TIMEOUT_SECONDS)
            self._thread = None
        
        self.client.close()
        logger.info("AutoScaler service stopped")
    
    def is_running(self) -> bool:
        with self._lock:
            return self._running
    
    def _run_loop(self):
        logger.info("AutoScaler control loop started")

        last_scaling_time = 0

        while self._running:
            try:
                current_time = time.time()

                self._collect_data()
                if current_time - last_scaling_time >= self.config.scaling_decision_interval_seconds:
                    self._make_scaling_decision()
                    last_scaling_time = current_time

            except Exception as e:
                logger.error(f"Error in autoscaler loop: {e}", exc_info=True)

            time.sleep(self.config.data_collection_interval_seconds)

        logger.info("AutoScaler control loop ended")
    
    def _collect_data(self):
        status = self.client.get_status()
        if not status:
            logger.warning("Failed to get status, skipping this iteration")
            return

        current_cpu = status.cpu_high_priority
        self._update_replica_tracking(status, current_cpu)
        self.cpu_history.append(current_cpu)
        logger.debug(f"Collected data: CPU={current_cpu:.2%}, Buffer size={len(self.cpu_history)}/{self.config.cpu_history_size}")

    def _update_replica_tracking(self, status, current_cpu: float):
        is_server_error = status.replicas == 1 and current_cpu == 1.0

        if is_server_error and self.last_known_replicas > 1:
            logger.debug(f"Server error detected, using last known replica count: {self.last_known_replicas}")
        elif not is_server_error:
            self.last_known_replicas = status.replicas

    def _make_scaling_decision(self):
        status = self.client.get_status()
        if not status:
            logger.warning("Failed to get status for scaling decision")
            return

        current_replicas = self._determine_current_replicas(status)
        if not self.cpu_history:
            logger.debug("No CPU data available for scaling decision")
            return

        cpu_metrics = self._calculate_cpu_metrics(current_replicas)
        adjusted_cpu = self._adjust_cpu_for_confidence(cpu_metrics)

        new_replicas = self._calculate_target_replicas(adjusted_cpu, current_replicas)
        constrained_replicas = self._apply_scaling_constraints(new_replicas, current_replicas)

        if constrained_replicas != current_replicas:
            self._execute_scaling(constrained_replicas, current_replicas, cpu_metrics)
        else:
            logger.debug(f"No scaling needed (CPU: {cpu_metrics['smoothed']:.2%}, Target: {self.config.target_cpu:.2%})")

    def _determine_current_replicas(self, status) -> int:
        if status.replicas == 1 and status.cpu_high_priority == 1.0 and self.last_known_replicas > 1:
            current_replicas = self.last_known_replicas
            logger.info(f"Server error detected, using last known replica count: {current_replicas}")
            return current_replicas
        return status.replicas

    def _calculate_cpu_metrics(self, current_replicas: int) -> dict:
        smoothed_cpu = sum(self.cpu_history) / len(self.cpu_history)
        current_cpu = self.cpu_history[-1]

        if current_cpu >= CRITICAL_CPU_THRESHOLD:
            smoothed_cpu = max(smoothed_cpu, current_cpu * CRITICAL_CPU_ADJUSTMENT_FACTOR)

        confidence = len(self.cpu_history) / self.config.cpu_history_size

        logger.info(f"Scaling decision: {current_replicas} replicas, CPU: {current_cpu:.2%}, Smoothed: {smoothed_cpu:.2%}, Confidence: {confidence:.1%}")

        return {
            'current': current_cpu,
            'smoothed': smoothed_cpu,
            'confidence': confidence
        }

    def _adjust_cpu_for_confidence(self, cpu_metrics: dict) -> float:
        return (self.config.target_cpu +
                (cpu_metrics['smoothed'] - self.config.target_cpu) * cpu_metrics['confidence'])

    def _calculate_target_replicas(self, adjusted_cpu: float, current_replicas: int) -> int:
        new_replicas = self.pid.update(adjusted_cpu, current_replicas)
        new_replicas = max(self.config.min_replicas,
                          min(new_replicas, self.config.max_replicas))

        components = self.pid.get_components()
        logger.info(f"PID calculation: error={components['error']:.3f}, "
                   f"output={components['total']:.2f}, "
                   f"suggested={new_replicas} replicas")

        return new_replicas

    def _apply_scaling_constraints(self, new_replicas: int, current_replicas: int) -> int:
        max_scale_down = max(1, int(current_replicas * MAX_SCALE_DOWN_PERCENTAGE))
        max_scale_up = max(3, int(current_replicas * MAX_SCALE_UP_PERCENTAGE))

        if new_replicas < current_replicas:
            return max(new_replicas, current_replicas - max_scale_down)
        elif new_replicas > current_replicas:
            return min(new_replicas, current_replicas + max_scale_up)

        return new_replicas

    def _execute_scaling(self, new_replicas: int, current_replicas: int, cpu_metrics: dict):
        logger.info(f"PID scaling: {current_replicas} -> {new_replicas} replicas "
                   f"(CPU: {cpu_metrics['current']:.2%}, Smoothed: {cpu_metrics['smoothed']:.2%})")

        if self.client.update_replicas(new_replicas):
            self._handle_successful_scaling(new_replicas)
        else:
            self._handle_failed_scaling(new_replicas)

    def _handle_successful_scaling(self, new_replicas: int):
        logger.info(f"Successfully scaled to {new_replicas} replicas")
        self.last_known_replicas = new_replicas

        verify_status = self.client.get_status()
        if verify_status and verify_status.replicas != new_replicas:
            logger.warning(f"Replica mismatch after update! Expected: {new_replicas}, Actual: {verify_status.replicas}")
            self.last_known_replicas = verify_status.replicas

    def _handle_failed_scaling(self, new_replicas: int):
        logger.error(f"Failed to scale to {new_replicas} replicas - update_replicas returned False")
        self.pid._integral *= INTEGRAL_RESET_FACTOR

