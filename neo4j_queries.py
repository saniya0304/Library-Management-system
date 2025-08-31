import time
from neo4j import GraphDatabase, basic_auth

URI = "bolt://localhost:7687"
USERNAME = "neo4j"
PASSWORD = "myneo4jpassword"

class Neo4jManager:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=basic_auth(user, password))
        self.session = self.driver.session()
    
    def close(self):
        self.session.close()
        self.driver.close()
    
    def execute_query(self, query, params=None):
        return self.session.run(query, params).data()
    
    def query1(self, name_pattern):
        return self.execute_query("""
            MATCH (b:Borrower) 
            WHERE toLower(b.name) CONTAINS toLower($pattern) 
            RETURN b.name AS name
        """, {"pattern": name_pattern})
    
    def query2(self):
        return self.execute_query("""
            MATCH (b:Borrower)-[r:BORROWED]->(book:Book {genre: 'Fiction'})
            RETURN b.name AS name, count(r) AS borrow_count
        """)
    
    def query3(self):
        return self.execute_query("""
            MATCH ()-[r:BORROWED]->(book:Book)
            RETURN book.title AS title, count(r) AS borrow_count
            ORDER BY borrow_count DESC LIMIT 5
        """)
    
    def query4(self):
        one_year_ago = (datetime.now() - timedelta(days=365)).strftime('%Y-%m-%d')
        return self.execute_query("""
            MATCH (b:Borrower)-[r:BORROWED]->(book:Book)
            WHERE r.borrowDate >= date($date)
            WITH b, count(r) AS loan_count
            WHERE loan_count > 2
            RETURN b.name AS name, loan_count
        """, {"date": one_year_ago})

def measure_performance(db, query_func, params=None):
    start = time.time()
    query_func(params) if params else query_func()
    first_time = (time.time() - start) * 1000
    
    times = []
    for _ in range(30):
        start = time.time()
        query_func(params) if params else query_func()
        times.append((time.time() - start) * 1000)
    
    return first_time, statistics.mean(times), statistics.stdev(times) / (len(times)**0.5) * 1.96

if __name__ == "__main__":
    neo4j = Neo4jManager(URI, USERNAME, PASSWORD)
    name_pattern = input("Enter name pattern: ")
    
    queries = {
        "Query 1": (neo4j.query1, name_pattern),
        "Query 2": (neo4j.query2,),
        "Query 3": (neo4j.query3,),
        "Query 4": (neo4j.query4,)
    }
    
    for name, (func, *args) in queries.items():
        first, avg, ci = measure_performance(neo4j, func, *args)
        print(f"{name}: First: {first:.2f}ms | Avg: {avg:.2f}ms | CI: ±{ci:.2f}ms")
    
    neo4j.close()