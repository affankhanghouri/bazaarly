import time
import redis
from redis.exceptions import RedisError


class SafeRedis:
    def __init__(self):
        self.client = None
        self.last_failed_attempt = 0
        self.reconnect_cooldown = 30  # seconds
        self._connect()

    def _should_attempt_connect(self) -> bool:
        """Only attempt to connect if the cooldown period has passed."""
        return (time.time() - self.last_failed_attempt) > self.reconnect_cooldown

    def _connect(self):
        if not self._should_attempt_connect():
            return

        try:
            self.client = redis.Redis(
                host="localhost",
                port=6379,
                db=0,
                decode_responses=True,
                socket_connect_timeout=2,
                socket_timeout=2,
            )
            self.client.ping()
            print("Redis connected successfully")
        except RedisError:
            self.client = None
            self.last_failed_attempt = time.time()
            print(f"Redis not available. Cooldown active for {self.reconnect_cooldown}s. Running without cache.")

    def get(self, key: str):
        try:
            if self.client is None:
                self._connect()

            if self.client is None:
                return None

            return self.client.get(key)

        except RedisError:
            self.client = None
            self.last_failed_attempt = time.time()
            return None

    def setex(self, key: str, ttl: int, value: str):
        try:
            if self.client is None:
                self._connect()

            if self.client is None:
                return False

            self.client.setex(key, ttl, value)
            return True

        except RedisError:
            self.client = None
            self.last_failed_attempt = time.time()
            return False

    def delete(self, key: str):
        try:
            if self.client is None:
                self._connect()

            if self.client is None:
                return False

            self.client.delete(key)
            return True

        except RedisError:
            self.client = None
            self.last_failed_attempt = time.time()
            return False


r = SafeRedis()