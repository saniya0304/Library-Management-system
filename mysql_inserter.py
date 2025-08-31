import mysql.connector
import csv
import os
from datetime import datetime

def create_tables_if_not_exist(conn):
    """Create database tables if they don't exist"""
    cursor = conn.cursor()
    
    # Create Books table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Books (
            BookID INT PRIMARY KEY,
            Title VARCHAR(255),
            Author VARCHAR(255),
            ISBN VARCHAR(20),
            PublicationYear INT,
            Genre VARCHAR(100),
            NumberOfCopies INT,
            AvailableCopies INT
        )
    """)
    
    # Create Borrowers table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Borrowers (
            BorrowerID INT PRIMARY KEY,
            Name VARCHAR(255),
            ContactInfo VARCHAR(255)
        )
    """)
    
    # Create Transactions table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS Transactions (
            TransactionID INT PRIMARY KEY,
            BookID INT,
            BorrowerID INT,
            BorrowDate DATE,
            DueDate DATE,
            ReturnDate DATE NULL,
            FOREIGN KEY (BookID) REFERENCES Books(BookID),
            FOREIGN KEY (BorrowerID) REFERENCES Borrowers(BorrowerID)
        )
    """)
    
    conn.commit()
    cursor.close()
    print("Tables verified/created successfully")

def insert_data_into_mysql(db_config, data_folder, size_key):
    conn = None
    cursor = None

    try:
        print(f"Connecting to MySQL for dataset size: {size_key}...")
        conn = mysql.connector.connect(**db_config)
        
        # Create tables if they don't exist
        create_tables_if_not_exist(conn)
        
        cursor = conn.cursor()

        # --- Clear existing data ... ---
        print("Clearing existing data...")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0;")
        
        # Use DELETE instead of TRUNCATE to avoid issues with foreign keys
        cursor.execute("DELETE FROM Transactions;")
        cursor.execute("DELETE FROM Borrowers;")
        cursor.execute("DELETE FROM Books;")
        
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1;")
        print("Existing data cleared.")

        # --- Insert Books ---
        books_file = os.path.join(data_folder, f'books_{size_key}.csv')
        if not os.path.exists(books_file):
            print(f"Error: Books file not found at {books_file}")
            return False
            
        with open(books_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader)
            print(f"Inserting books from {books_file}...")
            books_data = []
            for row in reader:
                try:
                    # Ensure all required fields are present
                    books_data.append((
                        int(row[0]), row[1], row[2], row[3], 
                        int(row[4]), row[5], int(row[6]), int(row[7])
                    ))
                except (IndexError, ValueError) as e:
                    print(f"Error processing book row: {row} - {e}")
                    continue
                    
            if books_data:
                cursor.executemany(
                    "INSERT INTO Books (BookID, Title, Author, ISBN, PublicationYear, Genre, NumberOfCopies, AvailableCopies) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                    books_data
                )
            print(f"Finished inserting {len(books_data)} books for size {size_key}.")

        # --- Insert Borrowers ---
        borrowers_file = os.path.join(data_folder, f'borrowers_{size_key}.csv')
        if not os.path.exists(borrowers_file):
            print(f"Error: Borrowers file not found at {borrowers_file}")
            return False
            
        with open(borrowers_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) # Skip header row
            print(f"Inserting borrowers from {borrowers_file}...")
            borrowers_data = []
            for row in reader:
                try:
                    borrowers_data.append((int(row[0]), row[1], row[2]))
                except (IndexError, ValueError) as e:
                    print(f"Error processing borrower row: {row} - {e}")
                    continue
                    
            if borrowers_data:
                cursor.executemany(
                    "INSERT INTO Borrowers (BorrowerID, Name, ContactInfo) VALUES (%s, %s, %s)",
                    borrowers_data
                )
            print(f"Finished inserting {len(borrowers_data)} borrowers for size {size_key}.")

        # --- Insert Transactions ---
        transactions_file = os.path.join(data_folder, f'transactions_{size_key}.csv')
        if not os.path.exists(transactions_file):
            print(f"Error: Transactions file not found at {transactions_file}")
            return False
            
        with open(transactions_file, 'r', encoding='utf-8') as f:
            reader = csv.reader(f)
            next(reader) # Skip header row
            print(f"Inserting transactions from {transactions_file}...")
            transactions_data = []
            for row in reader:
                try:
                    transaction_id = int(row[0])
                    book_id = int(row[1])
                    borrower_id = int(row[2])
                    borrow_date = datetime.strptime(row[3], '%Y-%m-%d').date()
                    due_date = datetime.strptime(row[4], '%Y-%m-%d').date()
                    
                    # Handle empty return_date string by setting it to None
                    return_date_str = row[5].strip() if len(row) > 5 else ''
                    return_date = datetime.strptime(return_date_str, '%Y-%m-%d').date() if return_date_str else None

                    transactions_data.append((transaction_id, book_id, borrower_id, borrow_date, due_date, return_date))
                except (IndexError, ValueError) as e:
                    print(f"Error processing transaction row: {row} - {e}")
                    continue
                    
            if transactions_data:
                cursor.executemany(
                    "INSERT INTO Transactions (TransactionID, BookID, BorrowerID, BorrowDate, DueDate, ReturnDate) VALUES (%s, %s, %s, %s, %s, %s)",
                    transactions_data
                )
            print(f"Finished inserting {len(transactions_data)} transactions for size {size_key}.")

        conn.commit() # Save all changes to the database
        print(f"Data for size {size_key} successfully committed to MySQL.")
        return True

    except mysql.connector.Error as err:
        print(f"Error inserting data into MySQL: {err}")
        if conn:
            conn.rollback() # Rollback changes if an error occurs
        return False
    finally:
        if cursor:
            cursor.close()
        if conn and conn.is_connected():
            conn.close()
            print("MySQL connection closed.")

if __name__ == "__main__":
    db_config = {
        'host': '127.0.0.1',
        'user': 'root',
        'password': 'mysecretpassword',
        'database': 'library_db'
    }
    
    # Construct the absolute path to the 'data' folder
    data_folder = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
    
    # Create database if it doesn't exist
    try:
        conn = mysql.connector.connect(
            host=db_config['host'],
            user=db_config['user'],
            password=db_config['password']
        )
        cursor = conn.cursor()
        cursor.execute(f"CREATE DATABASE IF NOT EXISTS {db_config['database']}")
        conn.commit()
        cursor.close()
        conn.close()
        print(f"Database {db_config['database']} verified/created")
    except mysql.connector.Error as err:
        print(f"Error creating database: {err}")

    
    sizes_to_insert = ['25'] # Only insert the 25K records dataset for now

    for size_key in sizes_to_insert:
        print(f"\n--- Starting data insertion for MySQL with dataset size: {size_key} ---")
        success = insert_data_into_mysql(db_config, data_folder, size_key)
        if success:
            print(f"--- Completed data insertion for MySQL with dataset size: {size_key} ---")
        else:
            print(f"--- Failed to insert data for size {size_key} ---")