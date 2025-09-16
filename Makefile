.PHONY: run install clean

# Install dependencies
install:
	pip3 install requests

# Run autoscaler with PID controller
run:
	./scaleit-darwin-arm64 --port 8123 &
	@sleep 2
	python3 -m src.main --target-cpu 0.80

# Clean up processes
clean:
	pkill -f scaleit-darwin-arm64 || true
	pkill -f "python.*src.main" || true