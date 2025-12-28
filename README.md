# Trading Automation Engine

A production-ready trading automation engine that executes multiple trading strategies concurrently against simulated live market data with real-time risk management, failure isolation, and graceful shutdown capabilities.

## Table of Contents
- [Architecture & Flow](#architecture--flow)
- [Async & Concurrency Model](#async--concurrency-model)
- [How to Run Using Docker](#how-to-run-using-docker)
- [Configuration Handling](#configuration-handling)
- [Logging & Health Checks](#logging--health-checks)
- [Production Improvements](#production-improvements)
- [Running Tests](#running-tests)

---

## Architecture & Flow

### System Overview

The Trading Automation Engine is built with Python 3.11+ using async/await patterns for concurrent execution. It simulates a production trading platform like Tradetron or Quantiply with the following capabilities:

- **Concurrent Strategy Execution**: Run 10-20 trading strategies simultaneously
- **Real-time Market Data**: Simulated market feed with 1-second tick intervals
- **Risk Management**: Automatic stop-loss and take-profit enforcement
- **Failure Isolation**: Individual strategy failures don't crash the system
- **Graceful Shutdown**: Automatic position closure at market close with summary report

### Component Architecture

```
src/
├── config/          # Configuration management (env vars, strategy loading)
│   ├── settings.py       # Pydantic settings with env variable support
│   └── strategy_loader.py # JSON strategy file parser and validator
│
├── models/          # Domain entities (Strategy, Position, Order, MarketTick)
│   ├── strategy.py       # Strategy state machine and lifecycle
│   ├── position.py       # Position tracking with PnL calculation
│   ├── order.py          # Order execution records
│   └── market_tick.py    # Market data tick structure
│
├── market/          # Market data simulation (feed, tick generation)
│   ├── data_feed.py      # Async market data broadcaster
│   └── tick_generator.py # Realistic price variation simulator
│
├── execution/       # Strategy execution (evaluator, risk manager, orders)
│   ├── strategy_executor.py # Entry/exit condition evaluator
│   ├── risk_manager.py      # Stop-loss/take-profit monitor
│   └── order_executor.py    # Order placement and ledger
│
├── orchestration/   # Main engine coordination and lifecycle
│   └── engine.py         # TradingEngine - main coordinator
│
├── monitoring/      # Logging and health checks
│   ├── logger.py         # Structured logging setup
│   └── health.py         # Health check endpoint
│
└── utils/           # Utilities (expression parser, time handling)
    └── condition_parser.py # Safe expression evaluator
```

### Key Components

1. **TradingEngine** (`orchestration/engine.py`)
   - Main orchestrator coordinating all components
   - Manages strategy lifecycle from loading to shutdown
   - Coordinates market feed and strategy executors
   - Handles graceful shutdown and position force-closure

2. **MarketDataFeed** (`market/data_feed.py`)
   - Generates and broadcasts market ticks every 1 second
   - Manages multiple instrument price feeds
   - Supports pub/sub pattern with asyncio.Queue
   - Respects market hours (MARKET_OPEN to MARKET_CLOSE)

3. **StrategyExecutor** (`execution/strategy_executor.py`)
   - Evaluates entry/exit conditions for each strategy
   - Manages strategy state transitions (CREATED → OPEN → CLOSED)
   - Integrates with RiskManager for PnL monitoring
   - Isolated failure handling per strategy

4. **RiskManager** (`execution/risk_manager.py`)
   - Real-time PnL calculation
   - Enforces stop-loss and take-profit limits
   - Triggers automatic exits when thresholds breached

5. **OrderExecutor** (`execution/order_executor.py`)
   - Simulates instant order execution
   - Maintains complete order ledger
   - Generates unique order IDs with timestamps

### Data Flow

The system follows this execution flow:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. INITIALIZATION                                           │
│    Load strategies.json → Validate → Create Executors       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 2. MARKET OPEN                                              │
│    Start MarketDataFeed → Begin tick generation @ 1Hz       │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 3. TICK BROADCAST (Every 1 second)                          │
│    MarketDataFeed → Generate Tick → Broadcast to all queues │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 4. STRATEGY EVALUATION (Parallel per strategy)              │
│    StrategyExecutor receives tick → Evaluate conditions     │
│    ├─ CREATED: Check entry condition                        │
│    │   └─ Met? → Execute BUY order → Transition to OPEN     │
│    └─ OPEN: Check exit condition + risk thresholds          │
│        └─ Met? → Execute SELL order → Transition to CLOSED  │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 5. RISK MONITORING (Continuous during OPEN)                 │
│    RiskManager → Calculate PnL → Check thresholds           │
│    ├─ PnL <= -max_loss → Trigger STOP_LOSS exit             │
│    └─ PnL >= max_profit → Trigger TARGET_HIT exit           │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│ 6. MARKET CLOSE                                             │
│    Force-close all OPEN positions → Generate summary        │
│    Summary: Total/Completed/Force-Closed/Failed counts      │
└─────────────────────────────────────────────────────────────┘
```

**Strategy State Machine**:
```
CREATED → OPEN → CLOSED (normal exit)
       ↓      ↓
       └─ FAILED
       ↓      ↓
       └─ FORCE_CLOSED (market close)
```

---

## Async & Concurrency Model

### Event Loop Architecture

The engine uses a **single-threaded, event-driven architecture** powered by Python's `asyncio`:

- **Single Event Loop**: All operations run in one asyncio event loop
- **Cooperative Multitasking**: Strategies yield control using async/await
- **Non-blocking I/O**: Zero blocking calls, everything is async
- **Task Isolation**: Each strategy runs in its own `asyncio.Task`

### Concurrency Pattern

#### 1. Strategy Task Isolation

Each strategy runs independently in its own asyncio Task:

```python
# Create one task per strategy
for executor in self.executors:
    task = asyncio.create_task(self._run_strategy(executor))
    self.strategy_tasks.append(task)
```

**Benefits**:
- One strategy failure doesn't crash others
- Independent execution pace per strategy
- Clean cancellation during shutdown

#### 2. Market Data Broadcasting

Market ticks are broadcast to all strategies via dedicated queues:

```python
# Each strategy gets its own queue
tick_queue = asyncio.Queue(maxsize=100)
await self.market_feed.subscribe(tick_queue)

# Market feed broadcasts to all queues
async def _broadcast_tick(tick):
    for queue in self.subscribers:
        queue.put_nowait(tick)  # Non-blocking
```

**Benefits**:
- Decoupled producer (market feed) from consumers (strategies)
- Buffering via queue prevents tick loss
- Back-pressure handling (queue full = drop tick)

#### 3. Concurrent Strategy Execution

Multiple strategies process the same tick simultaneously:

```python
# All strategies receive same tick concurrently
while running:
    tick = await tick_queue.get()  # Wait for next tick
    await executor.process_tick(tick)  # Process independently
```

**Benefits**:
- True parallelism for I/O-bound operations
- Shared market data, isolated state
- Deterministic execution order per strategy

### Failure Isolation

Strategies are wrapped in try/except to prevent cascade failures:

```python
try:
    await executor.process_tick(tick)
except Exception as e:
    # Mark THIS strategy as failed
    strategy.state = StrategyState.FAILED
    strategy.error_message = str(e)
    # Other strategies continue running
```

### Graceful Shutdown

Clean shutdown via asyncio cancellation:

```python
# Signal all tasks to stop
self.running = False
for task in self.strategy_tasks:
    task.cancel()

# Wait for all tasks to complete
await asyncio.gather(*tasks, return_exceptions=True)
```

### Performance Characteristics

- **Throughput**: 1 tick/second × N instruments → all strategies
- **Latency**: Sub-millisecond condition evaluation
- **Scalability**: Tested with 20+ concurrent strategies
- **Resource Usage**: Single-threaded, low memory footprint

---

## How to Run Using Docker

### Prerequisites

- Docker 20.10+ (for containerized deployment)
- Docker Compose (optional, for advanced setups)

### Basic Docker Usage

#### 1. Build the Image

```bash
# Build from project root
docker build -t trading-engine .

# Verify image created
docker images | grep trading-engine
```

#### 2. Run with Default Configuration

```bash
# Run with defaults (MARKET_OPEN=09:15, MARKET_CLOSE=15:20)
docker run trading-engine
```

**Default behavior**:
- Loads strategies from `config/strategies.json`
- Market hours: 09:15 to 15:20
- Log level: INFO

#### 3. Run with Custom Configuration

```bash
# Override environment variables
docker run \
  -e MARKET_OPEN=09:30 \
  -e MARKET_CLOSE=15:15 \
  -e LOG_LEVEL=DEBUG \
  -e STRATEGY_FILE=config/strategies.json \
  trading-engine
```

#### 4. Run with Custom Strategy File

```bash
# Mount custom strategy file
docker run \
  -v $(pwd)/my-strategies.json:/app/config/strategies.json \
  trading-engine
```

#### 5. Run in Detached Mode

```bash
# Run in background
docker run -d --name trading-engine-instance trading-engine

# View logs
docker logs -f trading-engine-instance

# Stop container
docker stop trading-engine-instance
```

#### 6. Interactive Mode with Shell Access

```bash
# Run with shell access
docker run -it trading-engine /bin/bash

# Inside container
python -m src
```

### Docker Compose (Recommended for Production)

A production-ready `docker-compose.yml` is provided with health checks, resource limits, log rotation, and automatic restarts.

#### Quick Start

```bash
# Start the engine (builds automatically if needed)
docker-compose up -d

# View real-time logs
docker-compose logs -f

# Check container status
docker-compose ps

# Stop gracefully (sends SIGTERM)
docker-compose stop

# Stop and remove containers
docker-compose down
```

#### Using Custom Configuration

1. **Copy the environment template**:
   ```bash
   cp .env.docker .env
   ```

2. **Edit `.env` file**:
   ```bash
   # .env
   MARKET_OPEN=09:30
   MARKET_CLOSE=15:15
   LOG_LEVEL=DEBUG
   STRATEGY_FILE=config/strategies.json
   ```

3. **Start with custom configuration**:
   ```bash
   docker-compose up -d
   ```

#### Production Features Included

The provided `docker-compose.yml` includes:

- **Health Checks**: Automatic health monitoring every 30 seconds
  ```yaml
  healthcheck:
    test: ["CMD", "python", "-m", "src", "--health"]
    interval: 30s
    timeout: 5s
    retries: 3
  ```

- **Resource Limits**: CPU and memory constraints
  ```yaml
  deploy:
    resources:
      limits:
        cpus: '1.0'
        memory: 512M
      reservations:
        cpus: '0.5'
        memory: 256M
  ```

- **Volume Mounts**: Persist configs and logs
  ```yaml
  volumes:
    - ./config:/app/config:ro    # Read-only config
    - ./logs:/app/logs            # Persistent logs
  ```

- **Log Rotation**: Automatic log management
  ```yaml
  logging:
    driver: "json-file"
    options:
      max-size: "10m"
      max-file: "3"
  ```

- **Auto-Restart**: Restart on failure (unless manually stopped)
  ```yaml
  restart: unless-stopped
  ```

#### Common Docker Compose Commands

```bash
# Validate configuration
docker-compose config

# Build without starting
docker-compose build

# Start with build
docker-compose up -d --build

# View logs from last 100 lines
docker-compose logs --tail=100

# Follow logs for specific service
docker-compose logs -f trading-engine

# Execute health check
docker-compose exec trading-engine python -m src --health

# Restart service
docker-compose restart

# View resource usage
docker stats trading-engine

# Scale (not recommended for this application)
# docker-compose up -d --scale trading-engine=2
```

#### Extending with Monitoring (Future)

The `docker-compose.yml` includes commented examples for adding:
- **Prometheus** for metrics collection
- **Grafana** for visualization

Uncomment and configure as needed for production monitoring.

### Health Checks in Docker

```bash
# Get container ID
docker ps

# Query health endpoint
docker exec <container_id> python -m src --health

# Example output:
# {
#   "status": "healthy",
#   "active_strategies": 12,
#   "failed_strategies": 0,
#   "uptime_seconds": 3425.5,
#   "market_feed_active": true
# }
```

### Docker Best Practices

1. **Multi-stage builds** (future): Separate build and runtime images
2. **Non-root user**: Run as non-privileged user (add to Dockerfile)
3. **Volume mounts**: Persist logs and configs outside container
4. **Resource limits**: Set memory/CPU limits in production
5. **Logging driver**: Use JSON logging driver for centralized logs

---

## Configuration Handling

### Environment Variables

Configuration is managed via environment variables with sensible defaults:

| Variable | Default | Type | Description |
|----------|---------|------|-------------|
| `MARKET_OPEN` | `09:15` | `str` | Market opening time (HH:MM format) |
| `MARKET_CLOSE` | `15:20` | `str` | Market closing time (HH:MM format) |
| `LOG_LEVEL` | `INFO` | `str` | Logging level (DEBUG/INFO/WARNING/ERROR) |
| `STRATEGY_FILE` | `config/strategies.json` | `str` | Path to strategy definitions file |

### Configuration Loading

The system uses **Pydantic Settings** for type-safe configuration:

```python
# src/config/settings.py
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    market_open: str = "09:15"
    market_close: str = "15:20"
    log_level: str = "INFO"
    strategy_file: str = "config/strategies.json"

    class Config:
        env_file = ".env"  # Optional .env file support
```

### Strategy Configuration File

Strategies are defined in JSON format (`config/strategies.json`):

```json
[
  {
    "strategy_id": "S1",
    "instrument": "NIFTY",
    "entry_condition": "price > 20100",
    "exit_condition": "price < 20050 OR time >= 15:20",
    "quantity": 50,
    "max_loss": 2000,
    "max_profit": 3000
  },
  {
    "strategy_id": "S2",
    "instrument": "BANKNIFTY",
    "entry_condition": "price > 45000 AND time >= 09:30",
    "exit_condition": "price < 44500 OR price > 46000",
    "quantity": 25,
    "max_loss": 1500,
    "max_profit": 2500
  }
]
```

#### Strategy Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `strategy_id` | `string` | Yes | Unique identifier for the strategy |
| `instrument` | `string` | Yes | Instrument to trade (e.g., NIFTY, BANKNIFTY) |
| `entry_condition` | `string` | Yes | Boolean expression for entry |
| `exit_condition` | `string` | Yes | Boolean expression for exit |
| `quantity` | `integer` | Yes | Number of units to trade (must be > 0) |
| `max_loss` | `number` | Yes | Stop-loss threshold in currency units (must be > 0) |
| `max_profit` | `number` | Yes | Take-profit threshold in currency units (must be > 0) |

#### Condition Syntax

Entry/exit conditions support:

- **Operators**: `>`, `<`, `>=`, `<=`, `==`
- **Logical**: `AND`, `OR`
- **Variables**:
  - `price`: Current market price (float)
  - `time`: Current time in HH:MM format (string)

**Examples**:
```python
"price > 20100"                          # Simple price condition
"price > 20100 AND price < 21000"        # Range condition
"price < 20050 OR time >= 15:20"         # Exit on price OR time
"time >= 09:30 AND time <= 15:00"        # Time window
```

### Configuration Validation

All configurations are validated at startup:

1. **Environment Variables**: Type checking via Pydantic
2. **Strategy File**: JSON schema validation
3. **Conditions**: Syntax validation using `simpleeval`
4. **Business Rules**:
   - Quantity must be positive
   - max_loss and max_profit must be positive
   - Time format must be HH:MM

**Validation Errors** cause immediate startup failure with clear error messages.

### Configuration Override Priority

1. Command-line environment variables (highest priority)
2. `.env` file variables
3. Default values in `settings.py` (lowest priority)

Example:
```bash
# .env file
MARKET_OPEN=09:15
LOG_LEVEL=INFO

# Command-line override
MARKET_OPEN=10:00 python -m src  # Uses 10:00, not 09:15
```

---

## Logging & Health Checks

### Logging Architecture

The system implements **structured logging** with context-aware formatters:

#### Log Levels

| Level | Use Case | Example |
|-------|----------|---------|
| `DEBUG` | Detailed diagnostics | Tick processing, condition evaluation |
| `INFO` | Normal operations | Strategy entry/exit, market open/close |
| `WARNING` | Recoverable issues | Queue full, price validation warnings |
| `ERROR` | Failures | Strategy failures, invalid configurations |

#### Log Format

```
[HH:MM:SS][CONTEXT] MESSAGE

Examples:
[10:16:02][S1] ENTRY @ 20110
[10:17:40][S1] EXIT @ 20135 | TARGET_HIT
[10:18:10][S2] EXIT @ 20080 | STOP_LOSS
[10:20:00][ENGINE] Loaded 20 strategies
[10:20:01][MARKET_FEED] Market data feed started
```

#### Context Tags

- `[MAIN]`: Main entry point operations
- `[ENGINE]`: Trading engine orchestration
- `[MARKET_FEED]`: Market data feed operations
- `[S1]`, `[S2]`, etc.: Strategy-specific logs
- `[CONFIG]`: Configuration loading

#### Logging Configuration

Set log level via environment variable:

```bash
# Development: Verbose logging
LOG_LEVEL=DEBUG python -m src

# Production: Minimal logging
LOG_LEVEL=WARNING python -m src

# Default: Balanced logging
LOG_LEVEL=INFO python -m src
```

#### Log Output Examples

**Startup Logs**:
```
[19:16:00][MAIN] Starting Trading Automation Engine
[19:16:00][MAIN] Configuration: MARKET_OPEN=09:15, MARKET_CLOSE=15:20, LOG_LEVEL=INFO
[19:16:00][ENGINE] Starting Trading Automation Engine
[19:16:00][CONFIG] Loaded 20 strategies from config/strategies.json
[19:16:00][ENGINE] Loaded 20 strategies
[19:16:00][ENGINE] Market data feed initialized for 3 instruments
[19:16:00][MARKET_FEED] Market data feed started
[19:16:00][ENGINE] Started 20 strategy execution tasks
```

**Trading Logs**:
```
[10:16:02][S1] ENTRY @ 20110
[10:16:15][S3] ENTRY @ 45050
[10:17:40][S1] EXIT @ 20135 | TARGET_HIT
[10:18:10][S2] EXIT @ 20080 | STOP_LOSS
[10:20:05][S3] EXIT @ 45100 | CONDITION_MET
```

**Shutdown Logs**:
```
[15:20:00][MARKET_FEED] Market hours ended, stopping feed
[15:20:00][ENGINE] Market closed or shutdown requested
[15:20:00][ENGINE] Initiating shutdown...
[15:20:00][ENGINE] Force-closing 3 open positions
[15:20:01][S5] EXIT @ 20120 | MARKET_CLOSE
[15:20:01][ENGINE] Shutdown complete

==================================================
=== SUMMARY ===
Total Strategies: 20
Completed: 15
Force-Closed: 3
Failed: 2
==================================================
```

### Health Checks

The system provides a health check endpoint for monitoring:

#### Health Check Command

```bash
# Local
python -m src --health

# Docker
docker exec <container_id> python -m src --health
```

#### Health Check Response

```json
{
  "status": "healthy",
  "active_strategies": 12,
  "failed_strategies": 0,
  "uptime_seconds": 3425.5,
  "market_feed_active": true
}
```

#### Health Metrics

| Field | Type | Description |
|-------|------|-------------|
| `status` | `string` | Overall health: "healthy" or "unhealthy" |
| `active_strategies` | `integer` | Number of CREATED or OPEN strategies |
| `failed_strategies` | `integer` | Number of FAILED strategies |
| `uptime_seconds` | `float` | Time since engine started (seconds) |
| `market_feed_active` | `boolean` | Whether market feed is running |

#### Health Status Logic

```python
status = "healthy" if (
    market_feed_active AND
    failed_strategies < total_strategies / 2
) else "unhealthy"
```

**Unhealthy Conditions**:
- Market feed not running
- More than 50% of strategies have failed
- Engine not started

#### Monitoring Integration

Health checks can be integrated with:

- **Docker**: `HEALTHCHECK` directive in Dockerfile
- **Kubernetes**: Liveness and readiness probes
- **Monitoring Tools**: Prometheus, Datadog, New Relic
- **Orchestration**: Docker Compose, Kubernetes health checks

Example Docker health check:
```dockerfile
HEALTHCHECK --interval=30s --timeout=3s --retries=3 \
  CMD python -m src --health || exit 1
```

---

## Production Improvements

For production deployment, the following enhancements are recommended:

### 1. Database Persistence

**Current**: All data is in-memory (lost on restart)

**Improvement**:
- **PostgreSQL/MongoDB**: Store strategies, orders, positions, PnL history
- **Time-series DB**: InfluxDB/TimescaleDB for tick data and metrics
- **Redis**: Cache frequently accessed data and maintain session state

**Benefits**:
- Audit trail for compliance
- Historical analysis and backtesting
- Crash recovery and resume capability
- Multi-instance data sharing

### 2. Real Market Data Integration

**Current**: Simulated market data with random price variation

**Improvement**:
- **Market Data Providers**: NSE, BSE, Bloomberg, Reuters
- **WebSocket Feeds**: Real-time tick-by-tick data
- **REST APIs**: Historical data, corporate actions, holidays
- **Data Quality**: Handle missing ticks, reconnections, data validation

**Example Integration**:
```python
# NSE WebSocket integration
from nsepy import get_history
from websocket import create_connection

async def real_market_feed():
    ws = create_connection("wss://nse.example.com/feed")
    while True:
        tick_data = json.loads(ws.recv())
        yield MarketTick(
            instrument=tick_data['symbol'],
            price=tick_data['ltp'],
            timestamp=datetime.now()
        )
```

### 3. Real Broker Integration

**Current**: Simulated order execution (instant fills)

**Improvement**:
- **Broker APIs**: Zerodha Kite, Upstox, Interactive Brokers
- **Order Management**: Pending orders, partial fills, rejections
- **Position Tracking**: Real-time P&L from broker
- **Margin Management**: Check available margin before order placement

**Example**:
```python
from kiteconnect import KiteConnect

class BrokerIntegration:
    async def place_order(self, symbol, qty, order_type):
        order_id = self.kite.place_order(
            variety=self.kite.VARIETY_REGULAR,
            exchange=self.kite.EXCHANGE_NSE,
            tradingsymbol=symbol,
            transaction_type=order_type,
            quantity=qty,
            order_type=self.kite.ORDER_TYPE_MARKET,
            product=self.kite.PRODUCT_MIS
        )
        return await self.wait_for_fill(order_id)
```

### 4. Advanced Risk Management

**Current**: Per-strategy stop-loss and take-profit

**Improvement**:
- **Portfolio-level Limits**: Max daily loss, max total exposure
- **Position Sizing**: Dynamic quantity based on account size
- **Margin Tracking**: Prevent over-leveraging
- **Drawdown Protection**: Circuit breaker if account loses X%
- **Correlation Risk**: Avoid correlated positions
- **VaR Calculation**: Value at Risk modeling

### 5. Strategy Backtesting

**Current**: Only live/simulated execution

**Improvement**:
- **Historical Replay**: Test strategies on past data
- **Performance Metrics**: Sharpe ratio, max drawdown, win rate
- **Walk-forward Testing**: Prevent overfitting
- **Multi-scenario Testing**: Bull/bear/sideways markets

### 6. Dynamic Strategy Control

**Current**: Strategies loaded at startup, run until close

**Improvement**:
- **Hot Reload**: Add/remove strategies without restart
- **Pause/Resume**: Temporarily disable strategies
- **Parameter Tuning**: Adjust thresholds on-the-fly
- **Admin API**: REST/WebSocket API for management

### 7. Observability & Monitoring

**Current**: Basic logging to stdout

**Improvement**:
- **Metrics**: Prometheus exporters for key metrics
  - Strategies active/failed
  - Orders per second
  - PnL per strategy/total
  - Latency (tick → order)
- **Dashboards**: Grafana dashboards for visualization
- **Distributed Tracing**: OpenTelemetry for request tracing
- **Alerting**: PagerDuty/Slack alerts on failures

### 8. Horizontal Scaling

**Current**: Single instance handles all strategies

**Improvement**:
- **Strategy Sharding**: Distribute strategies across instances
- **Load Balancer**: Route strategies based on instrument
- **Message Queue**: RabbitMQ/Kafka for tick distribution
- **Shared State**: Redis for cross-instance coordination

### 9. Event Sourcing & Audit Trail

**Current**: No historical state tracking

**Improvement**:
- **Event Store**: All state changes as immutable events
- **Replay Capability**: Reconstruct any point-in-time state
- **Compliance**: Full audit trail for regulators
- **Debugging**: Root cause analysis via event replay

### 10. Circuit Breakers & Safety

**Current**: Basic failure isolation

**Improvement**:
- **Auto Halt**: Stop all trading on abnormal conditions
  - Too many failures (> 50%)
  - Unusual P&L swings
  - Market data feed loss
  - Broker API errors
- **Manual Kill Switch**: Emergency stop via admin API
- **Rate Limiting**: Prevent order spam
- **Position Limits**: Max positions per instrument/total

---

## Running Tests

### Test Coverage: 74%

The project includes comprehensive unit and integration tests.

### Run All Tests

```bash
# Set PYTHONPATH and run all tests
PYTHONPATH=. pytest tests/ -v

# With coverage report
PYTHONPATH=. pytest tests/ --cov=src --cov-report=term --cov-report=html
```

### Run Specific Test Suites

```bash
# Unit tests only
PYTHONPATH=. pytest tests/unit -v

# Integration tests only
PYTHONPATH=. pytest tests/integration -v

# Specific test file
PYTHONPATH=. pytest tests/unit/test_risk_manager.py -v

# Specific test
PYTHONPATH=. pytest tests/unit/test_risk_manager.py::TestRiskManager::test_calculate_pnl_profit -v
```

### Coverage Report

After running tests with coverage:

```bash
# View HTML coverage report
open htmlcov/index.html
```

**Coverage by Module**:
- OrderExecutor: 100%
- Strategy Model: 100%
- TickGenerator: 96%
- StrategyLoader: 94%
- MarketDataFeed: 91%
- ConditionParser: 89%
- StrategyExecutor: 84%
- TradingEngine: 65%

### Test Structure

```
tests/
├── unit/                    # Unit tests for individual components
│   ├── test_condition_parser.py
│   ├── test_market_data_feed.py
│   ├── test_order_executor.py
│   ├── test_risk_manager.py
│   ├── test_strategy.py
│   ├── test_strategy_loader.py
│   └── test_tick_generator.py
│
└── integration/             # Integration tests for workflows
    ├── test_engine_integration.py
    └── test_strategy_executor_integration.py
```

---

## Tech Stack

- **Language**: Python 3.11+
- **Async Runtime**: asyncio (built-in)
- **Expression Parser**: simpleeval (safe eval for conditions)
- **Configuration**: pydantic-settings + python-dotenv
- **Testing**: pytest + pytest-asyncio + pytest-cov
- **Container**: Docker (python:3.11-slim base image)

---

## License

This is a technical assignment implementation.

---

## Quick Reference

### Docker Commands
```bash
docker build -t trading-engine .
docker run trading-engine
docker run -e MARKET_OPEN=09:30 -e LOG_LEVEL=DEBUG trading-engine
docker exec <container_id> python -m src --health
```

### Local Commands
```bash
python -m src
MARKET_OPEN=09:30 LOG_LEVEL=DEBUG python -m src
python -m src --health
```

### Testing Commands
```bash
PYTHONPATH=. pytest tests/ -v
PYTHONPATH=. pytest tests/ --cov=src --cov-report=html
open htmlcov/index.html
```
