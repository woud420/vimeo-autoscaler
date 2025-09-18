# Vimeo Autoscaler

Python-based autoscaler that uses PID control to maintain target CPU utilization for the ScaleIt service.

## Project Structure

```
vimeo-autoscaler/
├── src/
│   ├── main.py                 # Entry point, CLI argument parsing
│   ├── config.py               # Configuration settings
│   ├── api/
│   │   ├── autoscaler_service.py  # Main autoscaling service loop
│   │   └── pid_controller.py      # PID controller implementation
│   ├── client/
│   │   └── autoscaler.py          # HTTP client for ScaleIt API
│   └── model/
│       └── dto.py                  # Data transfer objects (Status, Metrics)
```

## PID Controller

The autoscaler uses a PID (Proportional-Integral-Derivative) controller to determine replica count adjustments:

- **Proportional (P)**: Responds to current CPU deviation from target
- **Integral (I)**: Accounts for accumulated error over time to eliminate steady-state error
- **Derivative (D)**: Predicts future error based on rate of change to reduce overshoot

### Key Parameters

- `kp = 10.0`: Proportional gain - how aggressively to respond to current error
- `ki = 0.5`: Integral gain - how much to consider historical error
- `kd = 2.0`: Derivative gain - how much to dampen rapid changes
- `setpoint = 0.80`: Target CPU utilization (80%)
- `output_limits = (-10, 10)`: Maximum replica change per iteration
- `integral_limit = 20.0`: Anti-windup limit to prevent integral term from growing unbounded

### Control Logic

1. Calculates error: `error = current_cpu - target_cpu`
2. Computes PID output: `output = kp*error + ki*integral + kd*derivative`
3. Converts output to replica adjustment (rounded)
4. When CPU > target: adds replicas to distribute load
5. When CPU < target: removes replicas to consolidate resources

## Usage

Assumes the scaleit service is running on 8123

```bash
python -m src.main --target-cpu 0.80
```

Assumes the scaleit binary is in the root folder and starts it with defaults

```bash
make run
```

Options:
- `--target-cpu`: Target CPU utilization (0.0-1.0, default: 0.80)
