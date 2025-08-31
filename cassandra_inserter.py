from cassandra.cluster import Cluster, BatchStatement
from cassandra.auth import PlainTextAuthProvider
from cassandra.query import BatchType
import csv
import os
from datetime import datetime, date
import uuid

def insert_data_into_cassandra(db_config, data_folder, size_key):
    cluster = None
    session = None
    try:
        print(f"Connecting to Cassandra for dataset size: {size_key}...")
        auth_provider = PlainTextAuthProvider(db_config['user'], db_config['password'])
        cluster = Cluster([db_config['host']], auth_provider=auth_provider)
        session = cluster.connect()

        keyspace_name = db_config['keyspace']

        # --- Create Keyspace if not exists ---
        print(f"Ensuring keyspace '{keyspace_name}' exists...")
        session.execute(f"""
            CREATE KEYSPACE IF NOT EXISTS {keyspace_name}
            WITH replication = {{'class': 'SimpleStrategy', 'replication_factor': 1}}
            AND durable_writes = true;
        """)
        session.set_keyspace(keyspace_name)
        print(f"Keyspace '{keyspace_name}' ensured.")

        # --- Create Tables if not exists (and clear data) ---
        print("Ensuring tables exist and clearing existing data...")

        session.execute("""
            CREATE TABLE IF NOT EXISTS Books (
                book_id int PRIMARY KEY,
                title text,
                author text,
                isbn text,
                publication_year int,
                genre text,
                num_copies int,
                available_copies int
            );
        """)
        session.execute("TRUNCATE Books;") 

        session.execute("""
            CREATE TABLE IF NOT EXISTS Borrowers (
                borrower_id int PRIMARY KEY,
                borrower_uuid uuid,
                name text,
                contact_info text
            );
        """)
        session.execute("TRUNCATE Borrowers;") 

        session.execute("""
            CREATE TABLE IF NOT EXISTS Transactions (
                transaction_id int,
                book_id int,
                borrower_id int,
                borrow_date date,
                due_date date,
                return_date date,
                PRIMARY KEY (transaction_id, borrow_date)
            );
        """)
        session.execute("TRUNCATE Transactions;") 
        print("Tables ensured and existing data cleared.")

        # --- Prepare Statements for Batch Insertion ---
        insert_book_stmt = session.prepare(
            "INSERT INTO Books (book_id, title, author, isbn, publication_year, genre, num_copies, available_copies) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        )
        insert_borrower_stmt = session.prepare(
            "INSERT INTO Borrowers (borrower_id, borrower_uuid, name, contact_info) VALUES (?, ?, ?, ?)"
        )
        insert_transaction_stmt = session.prepare(
            "INSERT INTO Transactions (transaction_id, book_id, borrower_id, borrow_date, due_date, return_date) VALUES (?, ?, ?, ?, ?, ?)"
        )

        BATCH_SIZE = 100 # Number of statements per batch

        # --- Insert Books ---
        books_file = os.path.join(data_folder, f'books_{size_key}.csv')
        with open(books_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) 
            print(f"Inserting books from {books_file}...")

            books_processed = 0
            book_batch = BatchStatement(batch_type=BatchType.UNLOGGED)
            for row_num, row in enumerate(reader):
                try:
                    book_batch.add(insert_book_stmt, (
                        int(row[0]), row[1], row[2], row[3], int(row[4]), row[5], int(row[6]), int(row[7])
                    ))
                    books_processed += 1
                    # Execute batch and create new one if BATCH_SIZE is reached
                    if len(book_batch) >= BATCH_SIZE: # Check length of batch itself
                        session.execute(book_batch)
                        book_batch = BatchStatement(batch_type=BatchType.UNLOGGED)
                except Exception as e:
                    print(f"Skipping malformed book row {row_num + 2}: {row} - Error: {e}")

            if len(book_batch) > 0: # Execute any remaining statements in the last partial batch
                session.execute(book_batch)
            print(f"Finished inserting {books_processed} books for size {size_key}.")

        # --- Insert Borrowers ---
        borrowers_file = os.path.join(data_folder, f'borrowers_{size_key}.csv')
        with open(borrowers_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) 
            print(f"Inserting borrowers from {borrowers_file}...")

            borrowers_processed = 0
            borrower_batch = BatchStatement(batch_type=BatchType.UNLOGGED)
            for row_num, row in enumerate(reader):
                try:
                    borrower_uuid_obj = uuid.UUID(row[1]) 
                    borrower_batch.add(insert_borrower_stmt, (
                        int(row[0]), borrower_uuid_obj, row[2], row[3]
                    ))
                    borrowers_processed += 1
                    if len(borrower_batch) >= BATCH_SIZE:
                        session.execute(borrower_batch)
                        borrower_batch = BatchStatement(batch_type=BatchType.UNLOGGED)
                except Exception as e:
                    print(f"Skipping malformed borrower row {row_num + 2}: {row} - Error: {e}")

            if len(borrower_batch) > 0:
                session.execute(borrower_batch)
            print(f"Finished inserting {borrowers_processed} borrowers for size {size_key}.")

        # --- Insert Transactions ---
        transactions_file = os.path.join(data_folder, f'transactions_{size_key}.csv')
        with open(transactions_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) # Skip header
            print(f"Inserting transactions from {transactions_file}...")

            transactions_processed = 0
            transaction_batch = BatchStatement(batch_type=BatchType.UNLOGGED)
            for row_num, row in enumerate(reader):
                try:
                    # Ensure date parsing handles empty strings for return_date
                    borrow_date_obj = datetime.strptime(row[3], '%Y-%m-%d').date()
                    due_date_obj = datetime.strptime(row[4], '%Y-%m-%d').date()
                    return_date_obj = datetime.strptime(row[5], '%Y-%m-%d').date() if row[5] else None

                    transaction_batch.add(insert_transaction_stmt, (
                        int(row[0]), int(row[1]), int(row[2]), borrow_date_obj, due_date_obj, return_date_obj
                    ))
                    transactions_processed += 1
                    if len(transaction_batch) >= BATCH_SIZE:
                        session.execute(transaction_batch)
                        transaction_batch = BatchStatement(batch_type=BatchType.UNLOGGED)
                except Exception as e:
                    print(f"Skipping malformed transaction row {row_num + 2}: {row} - Error: {e}")

            if len(transaction_batch) > 0:
                session.execute(transaction_batch)
            print(f"Finished inserting {transactions_processed} transactions for size {size_key}.")

        print(f"Data for size {size_key} successfully inserted into Cassandra.")

    except Exception as err:
        print(f"Error inserting data into Cassandra: {err}")
    finally:
        if cluster:
            cluster.shutdown()
            print("Cassandra connection closed.")

if __name__ == "__main__":
    db_config = {
        'host': 'localhost',
        'port': 9042,
        'user': 'cassandra',
        'password': 'cassandra',
        'keyspace': 'library_db'
    }
    data_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))

    sizes_to_insert = ['25', '50', '75', '100']

    for size_key in sizes_to_insert:
        print(f"\n--- Starting data insertion for Cassandra with dataset size: {size_key} ---")
        insert_data_into_cassandra(db_config, data_folder, size_key)
        print(f"--- Completed data insertion for Cassandra with dataset size: {size_key} ---")