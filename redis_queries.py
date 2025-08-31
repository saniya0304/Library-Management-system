import time
import redis
import statistics

r = redis.Redis(host='localhost', port=6379, db=0)

def redis_query1(name_pattern):
    return r.zrangebylex('borrower_names_lexical_index', f'[{name_pattern.lower()}', f'[{name_pattern.lower()}\xff')

def redis_query2():
    counts = r.hgetall('borrower_fiction_borrow_counts')
    return [{"Name": r.hget('borrower_name_map', bid).decode(), "borrow_count": int(count)} 
            for bid, count in counts.items()]

def redis_query3():
    top = r.zrevrange('book_borrow_summary_zset', 0, 4, withscores=True)
    return [{"Title": r.hget(f"book:{bid.decode()}", "Title").decode(), "borrow_count": int(score)} 
            for bid, score in top]

def redis_query4():
    one_year_ago = (datetime.now() - timedelta(days=365)).timestamp()
    return r.evalsha(LUA_SCRIPT_SHA, 0, str(one_year_ago))

def measure_redis_query(query_func, *args):
    start = time.time()
    query_func(*args)
    first_time = (time.time() - start) * 1000
    
    times = []
    for _ in range(30):
        start = time.time()
        query_func(*args)
        times.append((time.time() - start) * 1000)
    
    return first_time, statistics.mean(times), statistics.stdev(times) / (len(times)**0.5) * 1.96

if __name__ == "__main__":
    name_pattern = input("Enter name pattern: ")
    
    queries = {
        "Query 1": (redis_query1, name_pattern),
        "Query 2": (redis_query2,),
        "Query 3": (redis_query3,),
        "Query 4": (redis_query4,)
    }
    
    for name, (func, *args) in queries.items():
        first, avg, ci = measure_redis_query(func, *args)
        print(f"{name}: First: {first:.2f}ms | Avg: {avg:.2f}ms | CI: ±{ci:.2f}ms")