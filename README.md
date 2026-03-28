# Resilient API Gateway

A production-ready API Gateway proxy with **distributed rate limiting** (Token Bucket) and **circuit breaker** patterns, backed by Redis for distributed state management.

---

## Features

- **Token Bucket Rate Limiting** — per-client IP, state stored in Redis
- **Circuit Breaker** — CLOSED → OPEN → HALF_OPEN state machine, state stored in Redis
- **Fully Dockerized** — one-command setup with Docker Compose
- **Structured Logging** — JSON logs for all key events
- **Configurable via Environment Variables**

---

## Project Structure

```
my-api-gateway/
├── src/
│   ├── main.py
│   ├── config/settings.py
│   ├── services/
│   │   ├── redis_client.py
│   │   ├── rate_limiter.py
│   │   ├── circuit_breaker.py
│   │   └── proxy_service.py
│   └── routes/
│       ├── health_routes.py
│       └── proxy_routes.py
├── tests/
│   ├── unit/
│   │   ├── test_rate_limiter.py
│   │   └── test_circuit_breaker.py
│   └── integration/
│       └── test_proxy_service.py
├── upstream_service/
│   ├── app.py
│   └── Dockerfile
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── requirements.txt
└── README.md
```

---

## Setup Instructions

### Prerequisites
- Docker and Docker Compose installed

### 1. Clone the repository
```bash
git clone <your-repo-url>
cd my-api-gateway
```

### 2. Configure environment variables
```bash
cp .env.example .env
# Edit .env as needed
```

### 3. Start all services
```bash
docker-compose up --build -d
```

This starts three services:
- **redis** on port 6379
- **upstream-service** on port 5001
- **proxy-service** on port 5000

### 4. Verify services are healthy
```bash
docker-compose ps
curl http://localhost:5000/health
```

### 5. Run tests
```bash
docker-compose exec proxy-service pytest tests/ -v
```

---

## API Documentation

### 1. Health Check

**GET** `/health`

Returns the health status of the gateway and Redis connection.

**Response: 200 OK**
```json
{ "status": "healthy", "redis": "healthy" }
```

---

### 2. Proxy Endpoint

**ANY** `/proxy/{path}`

Forwards all requests to the configured `UPSTREAM_URL`. Supports GET, POST, PUT, DELETE, PATCH, HEAD, OPTIONS.

**Example:**
```bash
curl http://localhost:5000/proxy/users
curl -X POST http://localhost:5000/proxy/products -d '{"name":"Widget"}' -H "Content-Type: application/json"
```

**Rate Limit Exceeded — 429 Too Many Requests**
```json
{ "error": "Too many requests, please try again later." }
```
Headers include: `Retry-After: <seconds>`

**Circuit Open — 503 Service Unavailable**
```json
{ "error": "Service temporarily unavailable due to circuit open." }
```

**Upstream Unreachable — 502 Bad Gateway**
```json
{ "error": "Upstream service is unreachable." }
```

**Success** — forwards upstream status code, headers, and body directly.

---

### Upstream Dummy Service Endpoints

| Method | Path          | Description                          |
|--------|---------------|--------------------------------------|
| GET    | /health       | Health check                         |
| GET    | /users        | Returns a list of users              |
| GET    | /products     | Returns a list of products           |
| GET    | /fail         | Always returns 500 (test CB)         |
| GET    | /slow         | Sleeps 5s (test timeouts)            |
| POST   | /toggle-fail  | Toggles global fail mode on/off      |

---

## Architectural Decisions

### Rate Limiting — Token Bucket

The Token Bucket algorithm allows bursting up to `RATE_LIMIT_CAPACITY` tokens, refilling at `RATE_LIMIT_REFILL_RATE` tokens/second. State is stored in Redis as a Hash keyed by `rate_limit:{client_ip}`, containing `tokens` and `last_refill_time`.

Redis pipelines with `WATCH` are used to ensure atomic reads and writes, preventing race conditions in a distributed environment.

Client IP is extracted from the `X-Forwarded-For` header (first IP in the list) when present, falling back to the direct connection IP.

### Circuit Breaker

The circuit breaker tracks state for the upstream service in Redis under `circuit_breaker:upstream_service`. Three states are supported:

- **CLOSED** — normal operation; failures increment a counter
- **OPEN** — requests are rejected immediately (503); after `CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS`, transitions to HALF_OPEN
- **HALF_OPEN** — allows test requests through; consecutive successes close the circuit, any failure reopens it

5xx responses and connection errors both count as failures.

### Redis for Distributed State

Using Redis ensures that rate limit counters and circuit breaker states are shared across all proxy instances, making the gateway horizontally scalable.

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `PORT` | `5000` | Proxy service port |
| `REDIS_HOST` | `redis` | Redis hostname |
| `REDIS_PORT` | `6379` | Redis port |
| `UPSTREAM_URL` | `http://upstream-service:5001` | Upstream base URL |
| `RATE_LIMIT_CAPACITY` | `100` | Max tokens in bucket |
| `RATE_LIMIT_REFILL_RATE` | `10` | Tokens refilled per second |
| `CIRCUIT_BREAKER_FAILURE_THRESHOLD` | `5` | Failures before opening circuit |
| `CIRCUIT_BREAKER_RESET_TIMEOUT_SECONDS` | `30` | Seconds before OPEN → HALF_OPEN |
| `CIRCUIT_BREAKER_HALF_OPEN_SUCCESS_THRESHOLD` | `2` | Successes needed to close circuit |

---

## Testing Approach

### Unit Tests

Located in `tests/unit/`, using `unittest.mock` to isolate Redis:

- `test_rate_limiter.py` — tests token bucket logic: allow, deny, refill over time, fail-open on Redis error
- `test_circuit_breaker.py` — tests all state transitions: CLOSED→OPEN, OPEN→HALF_OPEN, HALF_OPEN→CLOSED, HALF_OPEN→OPEN

### Integration Tests

Located in `tests/integration/test_proxy_service.py`, using FastAPI's `TestClient` with mocked dependencies:

- Verifies 429 response when rate limited
- Verifies 503 response when circuit is open
- Verifies successful proxying records a circuit breaker success
- Verifies 5xx upstream response records a circuit breaker failure
- Verifies connection errors record a circuit breaker failure and return 502

### Running Tests

```bash
# All tests
docker-compose exec proxy-service pytest tests/ -v

# Unit tests only
docker-compose exec proxy-service pytest tests/unit/ -v

# Integration tests only
docker-compose exec proxy-service pytest tests/integration/ -v
```
