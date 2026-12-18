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

try:
    connection_status = redis_client.ping()
    if connection_status:
        print("Connected to Redis!")
    else:
        print("Not connected to Redis")
except redis.ConnectionError as ex:
    print(f"An error connecting to Redis {ex}")