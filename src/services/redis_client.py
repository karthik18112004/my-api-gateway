import redis
from src.config.settings import settings


class RedisClient:
    _instance = None

    def __init__(self):
        self.client = redis.Redis(
            host=settings.REDIS_HOST,
            port=settings.REDIS_PORT,
            decode_responses=True
        )

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def get(self, key: str):
        return self.client.get(key)

    def set(self, key: str, value, ex=None):
        return self.client.set(key, value, ex=ex)

    def hget(self, name: str, key: str):
        return self.client.hget(name, key)

    def hgetall(self, name: str):
        return self.client.hgetall(name)

    def hset(self, name: str, mapping: dict):
        return self.client.hset(name, mapping=mapping)

    def execute_pipeline(self, pipeline_func):
        pipe = self.client.pipeline()
        pipeline_func(pipe)
        return pipe.execute()

    def ping(self):
        return self.client.ping()
