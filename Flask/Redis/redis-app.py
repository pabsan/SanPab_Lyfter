from CacheManager import CacheManager
import os
from dotenv import load_dotenv


#load redis variables
load_dotenv()

cache_manager = CacheManager(
    host=os.getenv("REDIS_HOST"),
    port=int(os.getenv("REDIS_PORT")),
    password=os.getenv("REDIS_PASSWORD")
)

cache_manager.store_data("full_name", "Joe")
cache_manager.store_data("important_key","Important Value!",time_to_live=100)