import time
from typing import Optional, Tuple
from collections import deque


class PIDController:
    def __init__(
        self,
        kp: float = 10.0,      # Proportional gain
        ki: float = 0.5,       # Integral gain  
        kd: float = 2.0,       # Derivative gain
        setpoint: float = 0.80, # Target CPU (80%)
        output_limits: Tuple[float, float] = (-10, 10),  # Max replica change per iteration
        sample_time: float = 5.0,  # Expected time between samples
        integral_limit: float = 20.0  # Anti-windup limit for integral term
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
        
        self.error_history = deque(maxlen=100)
        
    def reset(self):
        self._integral = 0.0
        self._last_error = None
        self._last_time = None
        self._last_output = 0.0
        self.error_history.clear()
        
    def update(self, current_value: float, current_replicas: int) -> int:
        # Calculate error (negative because we want to decrease CPU by adding replicas)
        error = current_value - self.setpoint
        
        # Store error for analysis
        self.error_history.append(error)
        
        # Get current time
        current_time = time.time()
        
        # Calculate time delta
        if self._last_time is None:
            dt = self.sample_time
        else:
            dt = current_time - self._last_time
            
        # Proportional term
        p_term = self.kp * error
        
        # Integral term with anti-windup
        self._integral += error * dt
        self._integral = max(-self.integral_limit, min(self.integral_limit, self._integral))
        i_term = self.ki * self._integral
        
        # Derivative term
        if self._last_error is None:
            d_term = 0.0
        else:
            if dt > 0:
                derivative = (error - self._last_error) / dt
                d_term = self.kd * derivative
            else:
                d_term = 0.0
        
        output = p_term + i_term + d_term
        output = max(self.output_limits[0], min(self.output_limits[1], output))
        
        # Positive error (CPU too high) -> positive output -> more replicas
        # Negative error (CPU too low) -> negative output -> fewer replicas
        replica_adjustment = round(output)
        new_replicas = max(1, current_replicas + replica_adjustment)
        
        self._last_error = error
        self._last_time = current_time
        self._last_output = output
        
        return new_replicas
    
    def get_components(self) -> dict:
        if self._last_error is None:
            return {
                "p_term": 0.0,
                "i_term": 0.0,
                "d_term": 0.0,
                "total": 0.0,
                "error": 0.0
            }
        
        error = self._last_error
        p_term = self.kp * error
        i_term = self.ki * self._integral
        
        return {
            "p_term": p_term,
            "i_term": i_term,
            "d_term": 0.0,  # Would need to recalculate
            "total": self._last_output,
            "error": error,
            "integral": self._integral
        }

