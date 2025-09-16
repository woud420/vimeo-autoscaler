#!/usr/bin/env python3
import argparse
import logging
import signal
import sys
import time

from src.api.autoscaler_service import AutoScalerService
from src.config import AutoScalerConfig


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

logger = logging.getLogger(__name__)


def signal_handler(signum, frame, service: AutoScalerService):
    """Handle shutdown signals gracefully"""
    logger.info(f"Received signal {signum}, shutting down...")
    service.stop()
    sys.exit(0)


def main():
    parser = argparse.ArgumentParser(description='AutoScaler for ScaleIt Service')
    parser.add_argument(
        '--target-cpu',
        type=float,
        default=0.80,
        help='Target CPU utilization (0.0-1.0, default: 0.80)'
    )
    
    args = parser.parse_args()
    
    if not 0.0 < args.target_cpu <= 1.0:
        logger.error("Target CPU must be between 0.0 and 1.0")
        sys.exit(1)
    
    config = AutoScalerConfig(target_cpu=args.target_cpu)

    logger.info("Starting AutoScaler Service")
    logger.info(f"Configuration:")
    logger.info(f"  ScaleIt URL: {config.scaleit_base_url}")
    logger.info(f"  Target CPU: {config.target_cpu:.0%}")
    logger.info(f"  Poll Interval: {config.poll_interval_seconds}s")
    logger.info(f"  Replica Range: {config.min_replicas} - {config.max_replicas}")

    service = AutoScalerService(config)
    
    # Set up signal handlers for graceful shutdown
    signal.signal(signal.SIGINT, lambda s, f: signal_handler(s, f, service))
    signal.signal(signal.SIGTERM, lambda s, f: signal_handler(s, f, service))
    
    # Start the service
    service.start()
    
    # Keep the main thread alive
    try:
        while service.is_running():
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("Interrupted by user")
        service.stop()
    
    logger.info("AutoScaler Service shutdown complete")


if __name__ == '__main__':
    main()
