from neo4j import GraphDatabase
import csv
import os
from datetime import datetime

class Neo4jInserter:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def clear_data(self):
        with self.driver.session() as session:
            print("Clearing existing Neo4j data...")
            # Delete all nodes and relationships
            session.run("MATCH (n) DETACH DELETE n")
            print("Existing Neo4j data cleared.")

    def create_constraints(self):
        with self.driver.session() as session:
            print("Creating Neo4j constraints (uniqueness and indexing)...")
            # Create unique constraints for IDs to ensure data integrity and optimize lookups
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (b:Book) REQUIRE b.book_id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (br:Borrower) REQUIRE br.borrower_id IS UNIQUE")
            session.run("CREATE CONSTRAINT IF NOT EXISTS FOR (t:Transaction) REQUIRE t.transaction_id IS UNIQUE")
            print("Neo4j constraints ensured.")

    def insert_books(self, books_file):
        with self.driver.session() as session:
            print(f"Inserting books from {books_file}...")
            books_processed = 0
            with open(books_file, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader) # Skip header
                for row_num, row in enumerate(reader):
                    try:
                        book_id = int(row[0])
                        title = row[1]
                        author = row[2]
                        isbn = row[3]
                        publication_year = int(row[4])
                        genre = row[5]
                        num_copies = int(row[6])
                        available_copies = int(row[7])

                        session.run(
                            """
                            MERGE (b:Book {book_id: $book_id})
                            ON CREATE SET b.title = $title, b.author = $author, b.isbn = $isbn,
                                          b.publication_year = $publication_year, b.genre = $genre,
                                          b.num_copies = $num_copies, b.available_copies = $available_copies
                            ON MATCH SET b.title = $title, b.author = $author, b.isbn = $isbn,
                                         b.publication_year = $publication_year, b.genre = $genre,
                                         b.num_copies = $num_copies, b.available_copies = $available_copies
                            """,
                            book_id=book_id, title=title, author=author, isbn=isbn,
                            publication_year=publication_year, genre=genre,
                            num_copies=num_copies, available_copies=available_copies
                        )
                        books_processed += 1
                    except (ValueError, IndexError) as e:
                        print(f"Skipping malformed book row {row_num + 2}: {row} - Error: {e}")
            print(f"Finished inserting {books_processed} books.")

    def insert_borrowers(self, borrowers_file):
        with self.driver.session() as session:
            print(f"Inserting borrowers from {borrowers_file}...")
            borrowers_processed = 0
            with open(borrowers_file, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader) # Skip header
                for row_num, row in enumerate(reader):
                    try:
                        borrower_id = int(row[0])
                        # borrower_uuid = row[1] # Neo4j doesn't need UUID directly for node ID
                        name = row[2]
                        contact_info = row[3]

                        session.run(
                            """
                            MERGE (br:Borrower {borrower_id: $borrower_id})
                            ON CREATE SET br.name = $name, br.contact_info = $contact_info
                            ON MATCH SET br.name = $name, br.contact_info = $contact_info
                            """,
                            borrower_id=borrower_id, name=name, contact_info=contact_info
                        )
                        borrowers_processed += 1
                    except (ValueError, IndexError) as e:
                        print(f"Skipping malformed borrower row {row_num + 2}: {row} - Error: {e}")
            print(f"Finished inserting {borrowers_processed} borrowers.")

    def insert_transactions_and_relationships(self, transactions_file):
        with self.driver.session() as session:
            print(f"Inserting transactions and relationships from {transactions_file}...")
            transactions_processed = 0
            with open(transactions_file, 'r', encoding='utf-8') as f:
                reader = csv.reader(f)
                next(reader) # Skip header
                for row_num, row in enumerate(reader):
                    try:
                        transaction_id = int(row[0])
                        book_id = int(row[1])
                        borrower_id = int(row[2])
                        borrow_date_str = row[3]
                        due_date_str = row[4]
                        return_date_str = row[5] if row[5] else None

                        # Create Transaction node
                        session.run(
                            """
                            MERGE (t:Transaction {transaction_id: $transaction_id})
                            ON CREATE SET t.borrow_date = $borrow_date, t.due_date = $due_date, t.return_date = $return_date
                            ON MATCH SET t.borrow_date = $borrow_date, t.due_date = $due_date, t.return_date = $return_date
                            """,
                            transaction_id=transaction_id, borrow_date=borrow_date_str,
                            due_date=due_date_str, return_date=return_date_str
                        )

                        # Create relationships
                        # Ensure Book and Borrower nodes exist before creating relationships
                        session.run(
                            """
                            MERGE (b:Book {book_id: $book_id})
                            MERGE (br:Borrower {borrower_id: $borrower_id})
                            MERGE (t:Transaction {transaction_id: $transaction_id})
                            CREATE (br)-[:BORROWED {borrow_date: $borrow_date, due_date: $due_date, return_date: $return_date}]->(b)
                            CREATE (t)-[:INVOLVES_BOOK]->(b)
                            CREATE (t)-[:INVOLVES_BORROWER]->(br)
                            """,
                            book_id=book_id, borrower_id=borrower_id, transaction_id=transaction_id,
                            borrow_date=borrow_date_str, due_date=due_date_str, return_date=return_date_str
                        )
                        transactions_processed += 1
                    except (ValueError, IndexError) as e:
                        print(f"Skipping malformed transaction row {row_num + 2}: {row} - Error: {e}")
            print(f"Finished inserting {transactions_processed} transactions and relationships.")

if __name__ == "__main__":
    db_config = {
        'uri': 'bolt://localhost:7687', 
        'user': 'neo4j',                
        'password': 'myneo4jpassword' 
    }
    # Construct the absolute path to the 'data' folder
    data_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))

    # This script will be run for each dataset size. Start with the smallest '25'.
    sizes_to_insert = ['25', '50', '75', '100'] # Only insert the 250K records dataset for now

    for size_key in sizes_to_insert:
        print(f"\n--- Starting data insertion for Neo4j with dataset size: {size_key} ---")
        inserter = Neo4jInserter(db_config['uri'], db_config['user'], db_config['password'])
        try:
            inserter.clear_data()
            inserter.create_constraints() # Constraints must be created after clearing data and before insertion

            books_file = os.path.join(data_folder, f'books_{size_key}.csv')
            borrowers_file = os.path.join(data_folder, f'borrowers_{size_key}.csv')
            transactions_file = os.path.join(data_folder, f'transactions_{size_key}.csv')

            inserter.insert_books(books_file)
            inserter.insert_borrowers(borrowers_file)
            inserter.insert_transactions_and_relationships(transactions_file) # Inserts transactions and creates relationships

            print(f"Data for size {size_key} successfully inserted into Neo4j.")

        except Exception as err:
            print(f"Error inserting data into Neo4j: {err}")
        finally:
            inserter.close()
            print("Neo4j connection closed.")
        print(f"--- Completed data insertion for Neo4j with dataset size: {size_key} ---")