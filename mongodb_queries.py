import time
import numpy as np
from scipy import stats
from pymongo import MongoClient
from datetime import datetime, timedelta

dataset_size = "250k"

MONGO_HOST = "localhost"
MONGO_PORT = 27017
DB_NAME = "library_db_mongo"

def calculate_confidence_interval(data, confidence=0.95):
    a = 1.0 * np.array(data)
    n = len(a)
    if n < 2:
        return np.nan, np.nan
    m, se = np.mean(a), stats.sem(a)
    h = se * stats.t.ppf((1 + confidence) / 2., n-1)
    return m, h

def execute_single_query(db, query_func, params=None):
    start_time = time.time()
    query_func(db, params) if params else query_func(db)
    end_time = time.time()
    return (end_time - start_time) * 1000

def mongo_query1(db, name_pattern):
    return list(db.borrowers.aggregate([
        {"$match": {"Name": {"$regex": f"^{name_pattern.replace('%', '.*')}", "$options": "i"}}},
        {"$project": {"_id": 0, "Name": 1}},
        {"$group": {"_id": "$Name"}}
    ]))

def mongo_query2(db):
    return list(db.transactions.aggregate([
        {"$lookup": {"from": "books", "localField": "BookID", "foreignField": "BookID", "as": "book_info"}},
        {"$unwind": "$book_info"},
        {"$match": {"book_info.Genre": "Fiction"}},
        {"$lookup": {"from": "borrowers", "localField": "BorrowerID", "foreignField": "BorrowerID", "as": "borrower_info"}},
        {"$unwind": "$borrower_info"},
        {"$group": {"_id": "$borrower_info.BorrowerID", "Name": {"$first": "$borrower_info.Name"}, "borrow_count": {"$sum": 1}}},
        {"$project": {"_id": 0, "Name": 1, "borrow_count": 1}}
    ]))

def mongo_query3(db):
    return list(db.transactions.aggregate([
        {"$group": {"_id": "$BookID", "borrow_count": {"$sum": 1}}},
        {"$sort": {"borrow_count": -1}},
        {"$limit": 5},
        {"$lookup": {"from": "books", "localField": "_id", "foreignField": "BookID", "as": "book_info"}},
        {"$unwind": "$book_info"},
        {"$project": {"_id": 0, "Title": "$book_info.Title", "borrow_count": 1}}
    ]))

def mongo_query4(db):
    one_year_ago = datetime.now() - timedelta(days=365)
    return list(db.transactions.aggregate([
        {"$match": {"BorrowDate": {"$gte": one_year_ago}}},
        {"$group": {"_id": "$BorrowerID", "transaction_count": {"$sum": 1}, "transactions": {"$push": {"BorrowDate": "$BorrowDate", "ReturnDate": "$ReturnDate", "BookID": "$BookID"}}}},
        {"$match": {"transaction_count": {"$gt": 2}}},
        {"$unwind": "$transactions"},
        {"$lookup": {"from": "borrowers", "localField": "_id", "foreignField": "BorrowerID", "as": "borrower_info"}},
        {"$unwind": "$borrower_info"},
        {"$lookup": {"from": "books", "localField": "transactions.BookID", "foreignField": "BookID", "as": "book_details"}},
        {"$unwind": "$book_details"},
        {"$project": {"_id": 0, "Name": "$borrower_info.Name", "Title": "$book_details.Title", "BorrowDate": "$transactions.BorrowDate", "ReturnDate": "$transactions.ReturnDate"}}
    ]))

if __name__ == "__main__":
    print(f"Selected Dataset Size: {dataset_size}")
    print("DATA STATUS: Pre-loaded via mongodb_inserter.py")
    
    client = MongoClient(MONGO_HOST, MONGO_PORT, connectTimeoutMS=300000, socketTimeoutMS=3600000)
    db = client[DB_NAME]

    name_pattern = input("Enter borrower name pattern for Query 1 (e.g., 'S%'): ")
    
    queries = {
        "Query 1": {"func": mongo_query1, "params": name_pattern},
        "Query 2": {"func": mongo_query2, "params": None},
        "Query 3": {"func": mongo_query3, "params": None},
        "Query 4": {"func": mongo_query4, "params": None}
    }

    for query_name, query_info in queries.items():
        print(f"\n--- Testing {query_name} ---")
        
        first_run_time = execute_single_query(db, query_info["func"], query_info["params"])
        print(f"  First Execution Time: {first_run_time:.4f} ms")
        
        subsequent_times = []
        for _ in range(30):
            run_time = execute_single_query(db, query_info["func"], query_info["params"])
            subsequent_times.append(run_time)
        
        mean_time, ci_margin = calculate_confidence_interval(subsequent_times)
        print(f"  Average of 30 Subsequent Runs: {mean_time:.4f} ms")
        
        if not np.isnan(ci_margin):
            print(f"  95% CI (±): {ci_margin:.4f} ms")
    
    client.close()