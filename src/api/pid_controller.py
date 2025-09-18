import time
from typing import Optional, Tuple
from collections import deque

from src.config import PID_ERROR_HISTORY_SIZE


class PIDController:
    def __init__(
        self,
        kp: float = 5.0,
        ki: float = 0.2,
        kd: float = 3.0,
        setpoint: float = 0.80,
        output_limits: Tuple[float, float] = (-5, 5),
        sample_time: float = 5.0,
        integral_limit: float = 20.0
    ):
        self.kp = kp
        self.ki = ki
        self.kd = kd
        self.setpoint = setpoint
        self.output_limits = output_limits
        self.sample_time = sample_time
        self.integral_limit = integral_limit
        
        self._integral = 0.0
        self._last_error = None
        self._last_time = None
        self._last_output = 0.0
        
        self.error_history = deque(maxlen=PID_ERROR_HISTORY_SIZE)
        
    def reset(self):
        self._integral = 0.0
        self._last_error = None
        self._last_time = None
        self._last_output = 0.0
        self.error_history.clear()
        
    def update(self, current_value: float, current_replicas: int) -> int:
        error = current_value - self.setpoint
        self.error_history.append(error)

        current_time = time.time()
        time_delta = self._calculate_time_delta(current_time)

        p_term = self._calculate_proportional_term(error)
        i_term = self._calculate_integral_term(error, time_delta)
        d_term = self._calculate_derivative_term(error, time_delta)

        output = p_term + i_term + d_term
        output = self._clamp_output(output)

        new_replicas = self._calculate_new_replicas(output, current_replicas)

        self._update_state(error, current_time, output)

        return new_replicas
    
    def get_components(self) -> dict:
        if self._last_error is None:
            return self._get_empty_components()

        error = self._last_error
        p_term = self._calculate_proportional_term(error)
        i_term = self._calculate_integral_term_current()

        return {
            "p_term": p_term,
            "i_term": i_term,
            "d_term": 0.0,
            "total": self._last_output,
            "error": error,
            "integral": self._integral
        }

    def _calculate_time_delta(self, current_time: float) -> float:
        if self._last_time is None:
            return self.sample_time
        return current_time - self._last_time

    def _calculate_proportional_term(self, error: float) -> float:
        return self.kp * error

    def _calculate_integral_term(self, error: float, time_delta: float) -> float:
        self._integral += error * time_delta
        self._integral = max(-self.integral_limit, min(self.integral_limit, self._integral))
        return self.ki * self._integral

    def _calculate_integral_term_current(self) -> float:
        return self.ki * self._integral

    def _calculate_derivative_term(self, error: float, time_delta: float) -> float:
        if self._last_error is None or time_delta <= 0:
            return 0.0
        error_derivative = (error - self._last_error) / time_delta
        return self.kd * error_derivative

    def _clamp_output(self, output: float) -> float:
        return max(self.output_limits[0], min(self.output_limits[1], output))

    def _calculate_new_replicas(self, output: float, current_replicas: int) -> int:
        replica_adjustment = round(output)
        return max(1, current_replicas + replica_adjustment)

    def _update_state(self, error: float, current_time: float, output: float) -> None:
        self._last_error = error
        self._last_time = current_time
        self._last_output = output

    def _get_empty_components(self) -> dict:
        return {
            "p_term": 0.0,
            "i_term": 0.0,
            "d_term": 0.0,
            "total": 0.0,
            "error": 0.0
        }

