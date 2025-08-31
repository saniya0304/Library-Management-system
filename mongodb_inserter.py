from pymongo import MongoClient
import csv
import os
from datetime import datetime, date

def insert_data_into_mongodb(db_config, data_folder, size_key):
    client = None # Initialize client to None
    try:
        print(f"Connecting to MongoDB for dataset size: {size_key}...")
        client = MongoClient(db_config['host'], db_config['port'])
        db = client[db_config['database']]

        # Define collections
        books_collection = db['books']
        borrowers_collection = db['borrowers']
        transactions_collection = db['transactions']

        # --- Clear existing data for this size 
        print("Clearing existing data...")
        books_collection.delete_many({})
        borrowers_collection.delete_many({})
        transactions_collection.delete_many({})
        print("Existing data cleared.")

        # --- Insert Books ---
        books_file = os.path.join(data_folder, f'books_{size_key}.csv')
        with open(books_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader) # Skip header row
            print(f"Inserting books from {books_file}...")

            books_to_insert = []
            for row_num, row in enumerate(reader):
                try:
                    book_data = {
                        "book_id": int(row[0]),
                        "title": row[1],
                        "author": row[2],
                        "isbn": row[3],
                        "publication_year": int(row[4]),
                        "genre": row[5],
                        "num_copies": int(row[6]),
                        "available_copies": int(row[7])
                    }
                    books_to_insert.append(book_data)
                except (ValueError, IndexError) as e:
                    print(f"Skipping malformed book row {row_num + 2}: {row} - Error: {e}") # row_num + 2 for actual CSV row number

            if books_to_insert:
                books_collection.insert_many(books_to_insert)
            print(f"Finished inserting {len(books_to_insert)} books for size {size_key}.")

        # --- Insert Borrowers ---
        borrowers_file = os.path.join(data_folder, f'borrowers_{size_key}.csv')
        with open(borrowers_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader) # Skip header row
            print(f"Inserting borrowers from {borrowers_file}...")

            borrowers_to_insert = []
            for row_num, row in enumerate(reader):
                try:
                    borrower_data = {
                        "borrower_int_id": int(row[0]),
                        "borrower_uuid": row[1], # Store as string, MongoDB handles UUID format if needed
                        "name": row[2],
                        "contact_info": row[3]
                    }
                    borrowers_to_insert.append(borrower_data)
                except (ValueError, IndexError) as e:
                    print(f"Skipping malformed borrower row {row_num + 2}: {row} - Error: {e}")

            if borrowers_to_insert:
                borrowers_collection.insert_many(borrowers_to_insert)
            print(f"Finished inserting {len(borrowers_to_insert)} borrowers for size {size_key}.")

        # --- Insert Transactions ---
        transactions_file = os.path.join(data_folder, f'transactions_{size_key}.csv')
        with open(transactions_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            header = next(reader)
            print(f"Inserting transactions from {transactions_file}...")

            transactions_to_insert = []
            for row_num, row in enumerate(reader):
                try:
                    # Convert date strings to datetime objects
                    borrow_date_obj = datetime.strptime(row[3], '%Y-%m-%d')
                    due_date_obj = datetime.strptime(row[4], '%Y-%m-%d')
                    return_date_obj = datetime.strptime(row[5], '%Y-%m-%d') if row[5] else None # Handle empty string

                    transaction_data = {
                        "transaction_id": int(row[0]),
                        "book_id": int(row[1]),
                        "borrower_id": int(row[2]),
                        "borrow_date": borrow_date_obj,
                        "due_date": due_date_obj,
                        "return_date": return_date_obj
                    }
                    transactions_to_insert.append(transaction_data)
                except (ValueError, IndexError) as e:
                    print(f"Skipping malformed transaction row {row_num + 2}: {row} - Error: {e}")

            if transactions_to_insert:
                transactions_collection.insert_many(transactions_to_insert)
            print(f"Finished inserting {len(transactions_to_insert)} transactions for size {size_key}.")

        print(f"Data for size {size_key} successfully inserted into MongoDB.")

    except Exception as err:
        print(f"Error inserting data into MongoDB: {err}")
    finally:
        if client:
            client.close()
            print("MongoDB connection closed.")

if __name__ == "__main__":
    db_config = {
        'host': 'localhost',
        'port': 27017, # Default MongoDB port
        'database': 'library_db'
    }
    # Construct the absolute path to the 'data' folder
    data_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))

    # This script will be run for each dataset size. 
    sizes_to_insert = ['25', '50', '75', '100'] # Only insert the 250K records dataset for now

    for size_key in sizes_to_insert:
        print(f"\n--- Starting data insertion for MongoDB with dataset size: {size_key} ---")
        insert_data_into_mongodb(db_config, data_folder, size_key)
        print(f"--- Completed data insertion for MongoDB with dataset size: {size_key} ---")