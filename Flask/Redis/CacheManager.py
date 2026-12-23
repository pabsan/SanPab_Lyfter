import redis


class CacheManager:
    def __init__(self, host, port, password, *args, **kwargs):
        self.redis_client = redis.Redis(
            host=host,
            port=port,
            password=password,
            *args,
            **kwargs
        )
        connection_status = self.redis_client.ping()
        if connection_status:
            print("Connected to Redis!")
        else:
            print("Not connected to Redis")


    def store_data(self, key, value, time_to_live=None):
        try:
            if time_to_live is None:
                self.redis_client.set(key,value)
            else:
                self.redis_client.set(key,value,time_to_live)
        except redis.RedisError as error:
            print(f"An error occurred storing data in Redis {error}.")

    def get_data(self,key):
        try:
            output = self.redis_client.get(key)
            if output is not None:
                result = output.decode("utf-8")
                return result
            else:
                return None
        except redis.RedisError as error:
            print(f"Error from Redis {error}.")

    def delete_data_with_pattern(self,pattern):
        try:
            for key in self.redis_client.scan_iter(match=pattern):
                delete_key(key)
        except redis.RedisError as error:
            print(f"Error ocurred in Redis {error}.")

    def delete_key(self,key):
        try:
            output = self.redis_client.delete(key)
            return output == 1
        except redis.RedisError as error:
            print(f"Error in Redis {error}.")
            return False



