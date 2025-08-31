import redis
import csv
import os
from datetime import datetime, date

def insert_data_into_redis(db_config, data_folder, size_key):
    r = None # Initialize r (Redis client) to None
    try:
        print(f"Connecting to Redis for dataset size: {size_key}...")
        r = redis.Redis(
            host=db_config['host'], 
            port=db_config['port'], 
            db=db_config['db'],
            password=db_config.get('password') # Use .get() to handle cases without password
        )
        # Test connection
        r.ping() 
        print("Successfully connected to Redis.")

        # --- Clear existing data for this size 
        print("Clearing existing data...")
        for key_prefix in [f'book:{size_key}:', f'borrower:{size_key}:', f'transaction:{size_key}:']:
            keys_to_delete = r.keys(f"{key_prefix}*") 
            if keys_to_delete:
                r.delete(*keys_to_delete)
                print(f"Deleted {len(keys_to_delete)} keys with prefix '{key_prefix}'")
        print("Existing data cleared.")


        # --- Insert Books ---
        books_file = os.path.join(data_folder, f'books_{size_key}.csv')
        with open(books_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader) # Skip header row
            print(f"Inserting books from {books_file}...")

            books_processed = 0
            pipeline = r.pipeline() # Use a pipeline for efficiency
            for row_num, row in enumerate(reader):
                try:
                    # Redis key format: book:<size_key>:<book_id>
                    book_id = int(row[0])
                    book_key = f'book:{size_key}:{book_id}'

                    book_data = {
                        "book_id": book_id,
                        "title": row[1],
                        "author": row[2],
                        "isbn": row[3],
                        "publication_year": int(row[4]),
                        "genre": row[5],
                        "num_copies": int(row[6]),
                        "available_copies": int(row[7])
                    }
                    pipeline.hmset(book_key, book_data) # Store as a hash
                    books_processed += 1
                    # Execute pipeline in batches
                    if books_processed % 10000 == 0: # Commit every 10,000 records
                        pipeline.execute()
                        pipeline = r.pipeline() # Start a new pipeline
                except (ValueError, IndexError) as e:
                    print(f"Skipping malformed book row {row_num + 2}: {row} - Error: {e}")
            pipeline.execute() # Execute any remaining commands in the pipeline
            print(f"Finished inserting {books_processed} books for size {size_key}.")

        # --- Insert Borrowers ---
        borrowers_file = os.path.join(data_folder, f'borrowers_{size_key}.csv')
        with open(borrowers_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader) # Skip header row
            print(f"Inserting borrowers from {borrowers_file}...")

            borrowers_processed = 0
            pipeline = r.pipeline()
            for row_num, row in enumerate(reader):
                try:
                    borrower_id = int(row[0])
                    borrower_key = f'borrower:{size_key}:{borrower_id}'

                    borrower_data = {
                        "borrower_int_id": borrower_id,
                        "borrower_uuid": row[1],
                        "name": row[2],
                        "contact_info": row[3]
                    }
                    pipeline.hmset(borrower_key, borrower_data) # Store as a hash
                    borrowers_processed += 1
                    if borrowers_processed % 10000 == 0:
                        pipeline.execute()
                        pipeline = r.pipeline()
                except (ValueError, IndexError) as e:
                    print(f"Skipping malformed borrower row {row_num + 2}: {row} - Error: {e}")
            pipeline.execute()
            print(f"Finished inserting {borrowers_processed} borrowers for size {size_key}.")

        # --- Insert Transactions ---
        transactions_file = os.path.join(data_folder, f'transactions_{size_key}.csv')
        with open(transactions_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader) # Skip header row
            print(f"Inserting transactions from {transactions_file}...")

            transactions_processed = 0
            pipeline = r.pipeline()
            for row_num, row in enumerate(reader):
                try:
                    transaction_id = int(row[0])
                    transaction_key = f'transaction:{size_key}:{transaction_id}'

                    # Convert date strings to string format for Redis hash, as Redis hashes store strings
                    borrow_date_str = row[3]
                    due_date_str = row[4]
                    return_date_str = row[5] if row[5] else "" # Ensure it's an empty string if None

                    transaction_data = {
                        "transaction_id": transaction_id,
                        "book_id": int(row[1]),
                        "borrower_id": int(row[2]),
                        "borrow_date": borrow_date_str,
                        "due_date": due_date_str,
                        "return_date": return_date_str
                    }
                    pipeline.hmset(transaction_key, transaction_data) # Store as a hash
                    transactions_processed += 1
                    if transactions_processed % 10000 == 0:
                        pipeline.execute()
                        pipeline = r.pipeline()
                except (ValueError, IndexError) as e:
                    print(f"Skipping malformed transaction row {row_num + 2}: {row} - Error: {e}")
            pipeline.execute()
            print(f"Finished inserting {transactions_processed} transactions for size {size_key}.")

        print(f"Data for size {size_key} successfully inserted into Redis.")

    except redis.exceptions.ConnectionError as e:
        print(f"Error connecting to Redis: {e}. Make sure Redis is running and accessible.")
    except Exception as err:
        print(f"Error inserting data into Redis: {err}")
    finally:
        if r:

            # The connection is managed.
            print("Redis operation completed.")

if __name__ == "__main__":
    db_config = {
        'host': 'localhost',  # Or the IP of Redis instance
        'port': 6379,         
        'db': 0,              # Default Redis database number
        #'password': 'mysecretpassword' 
    }
    # Construct the absolute path to the 'data' folder
    data_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))

    # This script will be run for each dataset size. Start with the smallest '25'.
    sizes_to_insert = ['25', '50', '75', '100'] # Only insert the 250K records dataset for now

    for size_key in sizes_to_insert:
        print(f"\n--- Starting data insertion for Redis with dataset size: {size_key} ---")
        insert_data_into_redis(db_config, data_folder, size_key)
        print(f"--- Completed data insertion for Redis with dataset size: {size_key} ---")