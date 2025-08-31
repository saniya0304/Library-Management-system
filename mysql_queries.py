import time
import numpy as np
from scipy import stats
import mysql.connector

dataset_size = "1000k"

DB_HOST = "127.0.0.1"
DB_PORT = 3306
DB_USER = "root"
DB_PASSWORD = "mysecretpassword"
DB_NAME = "library_db"

def calculate_confidence_interval(data, confidence=0.95):
    a = 1.0 * np.array(data)
    n = len(a)
    if n < 2:
        return np.nan, np.nan
    m, se = np.mean(a), stats.sem(a)
    h = se * stats.t.ppf((1 + confidence) / 2., n-1)
    return m, h

def execute_single_query(conn, query, params=None):
    cursor = conn.cursor(dictionary=True)
    start_time = time.time()
    cursor.execute(query, params) if params else cursor.execute(query)
    cursor.fetchall()
    end_time = time.time()
    cursor.close()
    return (end_time - start_time) * 1000

query1_template = """
    SELECT DISTINCT br.Name
    FROM Books b 
    JOIN Transactions t ON b.BookID = t.BookID 
    JOIN Borrowers br ON t.BorrowerID = br.BorrowerID 
    WHERE br.Name LIKE %s;
"""

query2 = """
    SELECT br.Name, COUNT(*) AS borrow_count 
    FROM Borrowers br 
    JOIN Transactions t ON br.BorrowerID = t.BorrowerID 
    JOIN Books b ON t.BookID = b.BookID 
    WHERE b.Genre = 'Fiction' 
    GROUP BY br.BorrowerID, br.Name;
"""

query3 = """
    SELECT b.Title, COUNT(*) AS borrow_count 
    FROM Books b 
    JOIN Transactions t ON b.BookID = t.BookID 
    GROUP BY b.BookID, b.Title 
    ORDER BY borrow_count DESC 
    LIMIT 5;
"""

query4 = """
    SELECT br.Name, b.Title, t.BorrowDate, t.ReturnDate 
    FROM Borrowers br 
    JOIN Transactions t ON br.BorrowerID = t.BorrowerID 
    JOIN Books b ON t.BookID = b.BookID 
    WHERE br.BorrowerID IN (
        SELECT BorrowerID 
        FROM Transactions 
        WHERE BorrowDate >= DATE_SUB(CURDATE(), INTERVAL 1 YEAR) 
        GROUP BY BorrowerID 
        HAVING COUNT(*) > 2
    );
"""

if __name__ == "__main__":
    print(f"Selected Dataset Size: {dataset_size}")
    print("DATA STATUS: Pre-loaded via mysql_inserter.py")
    
    conn = None
    try:
        conn = mysql.connector.connect(
            host=DB_HOST,
            port=DB_PORT,
            user=DB_USER,
            password=DB_PASSWORD,
            database=DB_NAME
        )
        print(f"\nConnected to MySQL database '{DB_NAME}' for query execution!")

        name_pattern = input("Enter borrower name pattern for Query 1 (e.g., 'S%'): ")
        
        queries_to_test = {
            "Query 1": {"query": query1_template, "params": (name_pattern,)},
            "Query 2": {"query": query2, "params": None},
            "Query 3": {"query": query3, "params": None},
            "Query 4": {"query": query4, "params": None}
        }

        for query_name, query_info in queries_to_test.items():
            print(f"\n--- Testing {query_name} ---")
            
            first_run_time = execute_single_query(conn, query_info["query"], query_info["params"])
            print(f"  First Execution Time: {first_run_time:.4f} ms")
            
            subsequent_times = []
            for _ in range(30):
                run_time = execute_single_query(conn, query_info["query"], query_info["params"])
                subsequent_times.append(run_time)
            
            mean_time, ci_margin = calculate_confidence_interval(subsequent_times)
            print(f"  Average of 30 Subsequent Runs: {mean_time:.4f} ms")
            
            if not np.isnan(ci_margin):
                 print(f"  95% CI (±): {ci_margin:.4f} ms")
        
        print("\n--- Query Tests Finished ---")
        
    except mysql.connector.Error as err:
        print(f"Error: {err}")
    finally:
        if conn and conn.is_connected():
            conn.close()