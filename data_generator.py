import csv
from faker import Faker
import random
from datetime import datetime, timedelta
import uuid # For generating UUIDs which are useful for some NoSQL DBs
import os # For creating directories

fake = Faker()

def generate_books(num_books):
    books = []
    generated_isbns = set() # A set to store generated ISBNs and check for uniqueness

    for i in range(num_books):
        book_id = i + 1
        title = fake.sentence(nb_words=random.randint(3, 8)).replace('.', '')
        author = fake.name()

        # Ensure unique ISBN
        isbn = fake.isbn13().replace('-', '')
        while isbn in generated_isbns:
            isbn = fake.isbn13().replace('-', '') # Generate new ISBN until unique
        generated_isbns.add(isbn)

        publication_year = random.randint(1900, 2024)
        genre = random.choice(['Fiction', 'Science', 'History', 'Fantasy', 'Biography', 'Thriller', 'Romance', 'Science Fiction', 'Poetry', 'Drama'])
        num_copies = random.randint(1, 10)
        available_copies = random.randint(0, num_copies)
        books.append([book_id, title, author, isbn, publication_year, genre, num_copies, available_copies])
    return books

def generate_borrowers(num_borrowers):
    borrowers = []
    for i in range(num_borrowers):
        # For databases that use UUIDs (like Cassandra), generated one here.
        # For MySQL,used the integer ID.
        borrower_int_id = i + 1
        borrower_uuid = uuid.uuid4()
        name = fake.name()
        contact_info = fake.email()
        borrowers.append([borrower_int_id, borrower_uuid, name, contact_info])
    return borrowers

def generate_transactions(num_transactions, book_int_ids, borrower_int_ids):
    transactions = []
    # Add a check for empty lists to prevent errors if no books or borrowers are generated
    if not book_int_ids or not borrower_int_ids:
        print("Warning: Cannot generate transactions as there are no book_int_ids or borrower_int_ids.")
        return []

    for i in range(num_transactions):
        transaction_id = i + 1
        # Pick a random existing book and borrower ID from the generated lists
        book_id = random.choice(book_int_ids)
        borrower_id = random.choice(borrower_int_ids)

        borrow_date = fake.date_between(start_date="-2y", end_date="today")
        due_date = borrow_date + timedelta(days=random.randint(7, 30))

        # Simulate some books being returned (80% chance)
        return_date = None
        if random.random() < 0.8:
            return_date = fake.date_between_dates(date_start=borrow_date, date_end=due_date + timedelta(days=10))

        transactions.append([transaction_id, book_id, borrower_id, borrow_date, due_date, return_date])
    return transactions

def write_to_csv(data, filename, header):
    with open(filename, 'w', newline='', encoding='utf-8') as file:
        writer = csv.writer(file)
        writer.writerow(header)
        writer.writerows(data)
    print(f"Generated {len(data)} records for {filename}")

if __name__ == "__main__":
    # Define the total number of records for each dataset size.
  
    # split these totals across Books, Borrowers, and Transactions.
    dataset_totals = {
        '25': 250000,
        '50': 500000,
        '75': 750000,
        '100': 1000000,
    }

    # Proportions across entity types for a balanced dataset
    # Sum of proportions should be 1.0 or 100%
    # Here, roughly 40% books, 20% borrowers, 40% transactions.
    entity_proportions = {
        'books': 0.40,
        'borrowers': 0.20,
        'transactions': 0.40,
    }

   
  
    data_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data'))
    if not os.path.exists(data_dir):
        os.makedirs(data_dir)
        print(f"Created data directory: {data_dir}")

    for size_key, total_records in dataset_totals.items():
        print(f"--- Generating data for dataset size: {size_key} (Total: {total_records} records) ---")

        num_books = int(total_records * entity_proportions['books'])
        num_borrowers = int(total_records * entity_proportions['borrowers'])
        num_transactions = int(total_records * entity_proportions['transactions'])

        # Ensure to generate enough unique IDs for transactions to pick from
        
        # These caps can be adjusted based on your data distribution needs.
        MAX_UNIQUE_BOOKS = 400000 # Max books generated for the largest dataset
        MAX_UNIQUE_BORROWERS = 200000 # Max borrowers generated for the largest dataset

        # Generate books
        books_data = generate_books(min(num_books, MAX_UNIQUE_BOOKS))
        write_to_csv(books_data, os.path.join(data_dir, f'books_{size_key}.csv'),
                     ['BookID', 'Title', 'Author', 'ISBN', 'PublicationYear', 'Genre', 'NumberOfCopies', 'AvailableCopies'])

        # Generate borrowers
        borrowers_data = generate_borrowers(min(num_borrowers, MAX_UNIQUE_BORROWERS))
        write_to_csv(borrowers_data, os.path.join(data_dir, f'borrowers_{size_key}.csv'),
                     ['BorrowerIntID', 'BorrowerUUID', 'Name', 'ContactInfo'])

        # Extract Integer IDs for transactions
        book_int_ids = [book[0] for book in books_data]
        borrower_int_ids = [borrower[0] for borrower in borrowers_data]

        # Ensure transactions don't exceed what can be generated from existing books/borrowers
        # Calculate maximum possible transactions based on available unique books and borrowers
        max_possible_transactions = len(book_int_ids) * len(borrower_int_ids)
        # Cap the number of transactions to be generated by the calculated maximum
        num_transactions = min(num_transactions, max_possible_transactions)

        # Generate transactions
        transactions_data = generate_transactions(num_transactions, book_int_ids, borrower_int_ids)
        write_to_csv(transactions_data, os.path.join(data_dir, f'transactions_{size_key}.csv'),
                     ['TransactionID', 'BookID', 'BorrowerID', 'BorrowDate', 'DueDate', 'ReturnDate'])
        print("-" * 50)