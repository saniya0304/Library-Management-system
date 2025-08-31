import time
import numpy as np
from scipy import stats
from cassandra.cluster import Cluster
from cassandra.query import SimpleStatement
import os

dataset_size = "1000k"

CASSANDRA_HOSTS = ['127.0.0.1']
KEYSPACE = 'library'

def calculate_confidence_interval(data, confidence=0.95):
    a = 1.0 * np.array(data)
    n = len(a)
    if n < 2:
        return np.nan, np.nan
    m, se = np.mean(a), stats.sem(a)
    h = se * stats.t.ppf((1 + confidence) / 2., n-1)
    return m, h

def execute_query_and_get_results(session, query_str, params=None):
    return list(session.execute(query_str, params)) if params else list(session.execute(query_str))

def cassandra_query1(session, name_pattern):
    name_prefix = name_pattern[0].lower()
    query_cql = "SELECT name FROM borrowers_by_name_prefix WHERE name_prefix = %s;"
    all_rows = execute_query_and_get_results(session, query_cql, (name_prefix,))
    return sorted([row.name for row in all_rows if row.name.lower().startswith(name_pattern.lower())])

def cassandra_query2(session):
    cql_query = "SELECT borrower_id FROM transactions_by_borrower_genre WHERE genre = 'Fiction' ALLOW FILTERING;"
    fiction_trans = execute_query_and_get_results(session, cql_query)
    borrower_counts = {}
    for row in fiction_trans:
        borrower_counts[row.borrower_id] = borrower_counts.get(row.borrower_id, 0) + 1
    
    results = []
    for borrower_id, count in borrower_counts.items():
        name_row = execute_query_and_get_results(session, f"SELECT name FROM borrowers WHERE borrower_id = {borrower_id}")
        name = name_row[0].name if name_row else "Unknown"
        results.append({"Name": name, "borrow_count": count})
    return results

def cassandra_query3(session):
    rows = execute_query_and_get_results(session, "SELECT book_id, title, total_borrows FROM book_borrow_summary;")
    return [{"Title": row.title, "borrow_count": row.total_borrows} for row in sorted(rows, key=lambda x: x.total_borrows, reverse=True)[:5]]

def cassandra_query4(session):
    one_year_ago = datetime.now().date() - timedelta(days=365)
    borrower_ids = [row.borrower_id for row in execute_query_and_get_results(session, "SELECT borrower_id FROM borrowers")]
    eligible_borrowers = []
    for borrower_id in borrower_ids:
        count = session.execute(f"SELECT COUNT(*) FROM borrower_transactions_by_date WHERE borrower_id = {borrower_id} AND borrow_date >= '{one_year_ago}' ALLOW FILTERING")[0].count
        if count > 2: eligible_borrowers.append(borrower_id)
    
    results = []
    for borrower_id in eligible_borrowers:
        trans = execute_query_and_get_results(session, f"SELECT book_id, borrow_date, return_date FROM borrower_transactions_by_date WHERE borrower_id = {borrower_id} AND borrow_date >= '{one_year_ago}' ALLOW FILTERING")
        name = execute_query_and_get_results(session, f"SELECT name FROM borrowers WHERE borrower_id = {borrower_id}")[0].name
        for t in trans:
            title_row = execute_query_and_get_results(session, f"SELECT title FROM books WHERE book_id = {t.book_id}")
            title = title_row[0].title if title_row else "Unknown"
            results.append({"Name": name, "Title": title, "BorrowDate": t.borrow_date, "ReturnDate": t.return_date})
    return results

def measure_cassandra_query(session, query_func, query_name, *args):
    start = time.time()
    results = query_func(session, *args)
    first_time = (time.time() - start) * 1000
    
    times = []
    for _ in range(30):
        start = time.time()
        query_func(session, *args)
        times.append((time.time() - start) * 1000)
    
    mean, ci = calculate_confidence_interval(times)
    return first_time, mean, ci, results

if __name__ == "__main__":
    print(f"Selected Dataset Size: {dataset_size}")
    print("DATA STATUS: Pre-loaded via cassandra_inserter.py")
    
    cluster = Cluster(CASSANDRA_HOSTS)
    session = cluster.connect(KEYSPACE)
    
    name_pattern = input("Enter name pattern for Query 1 (e.g., 'J'): ")
    
    queries = {
        "Query 1": (cassandra_query1, name_pattern),
        "Query 2": (cassandra_query2,),
        "Query 3": (cassandra_query3,),
        "Query 4": (cassandra_query4,)
    }
    
    for name, args in queries.items():
        first_time, mean, ci, _ = measure_cassandra_query(session, *args)
        print(f"\n{name}: First: {first_time:.2f}ms | Avg: {mean:.2f}ms | CI: ±{ci:.2f}ms")
    
    cluster.shutdown()