import redis
import os
from dotenv import load_dotenv


#load redis variables
load_dotenv()

redis_client = redis.Redis(
    host=os.getenv("REDIS_HOST"),
    port=int(os.getenv("REDIS_PORT")),
    password=os.getenv("REDIS_PASSWORD")
)

def store_data(key, value, time_to_live=None):
    try:
        if time_to_live is None:
            redis_client.set(key,value)
            print(f"Key {key} was created with value {value}.")
        else:
            redis_client.set(key,value,time_to_live)
            print(f"Key {key} was created with value {value} with time to live {time_to_live}.")
    except redis.RedisError as error:
        print(f"An error occurred storing data in Redis {error}.")

def check_key(key):
    try:
        key_exists = redis_client.exists(key)
        if key_exists:
            print(f"{key} exists in Redis")
            ttl = redis_client.ttl(key)
            if ttl:
                print(f"Key {key} has ttl of {ttl} in Redis.")
            return True, ttl
        print(f"Key {key} in Redis does not exists in Redis")
        return False, None
    except redis.RedisError as error:
        print(f"A error ocurred in Redis {error}.")
        return False, None

def get_data(key):
    try:
        output = redis_client.get(key)
        if output is not None:
            result = output.decode("utf-8")
            print(f"Value {result} for key {key}.")
            return result
        else:
            print(f"Value not found for {key}.")
            return None
    except redis.RedisError as error:
        print(f"Error from Redis {error}.")

def delete_data_with_pattern(pattern):
    try:
        for key in redis_client.scan_iter(match=pattern):
            delete_key(key)
    except redis.RedisError as error:
        print(f"Error ocurred in Redis {error}.")

def delete_key(key):
    try:
        output = redis_client.delete(key)
        if output > 0:
            print(f"Key {key} has been deleted.")
        else:
            print(f"Key {key} not found.")
        return output == 1
    except redis.RedisError as error:
        print(f"Error in Redis {error}.")
        return False

try:
    connection_status = redis_client.ping()
    if connection_status:
        print("Connected to Redis!")
    else:
        print("Not connected to Redis")
    store_data("Name","Kaisito")
    store_data("New_year","2026",20)

    key_exists, ttl = check_key("New_year")
    print("Key exists: ", key_exists)
    print("Key ttl: ", ttl)
    value = get_data("Name")
    print("Value: ", value)
    result = delete_key("Name")
    print("Key Delete: ", result)
    delete_data_with_pattern("getUsers:*")
except redis.ConnectionError as ex:
    print(f"An error connecting to Redis {ex}")

