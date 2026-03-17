import sqlite3
import random
from datetime import datetime, timedelta

def create_and_populate_db():
    conn = sqlite3.connect('sales.db')
    cursor = conn.cursor()
    
    # Create table
    cursor.execute('''
    CREATE TABLE IF NOT EXISTS sales (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        order_date TEXT,
        product TEXT,
        category TEXT,
        region TEXT,
        sales REAL
    )
    ''')
    
    # Clear existing data just in case
    cursor.execute('DELETE FROM sales')
    
    products = {
        'Electronics': ['Laptop', 'Smartphone', 'Tablet', 'Headphones'],
        'Furniture': ['Chair', 'Desk', 'Bookshelf'],
        'Office Supplies': ['Pens', 'Paper', 'Stapler']
    }
    regions = ['North', 'South', 'East', 'West']
    
    start_date = datetime(2023, 1, 1)
    
    sample_data = []
    
    # Generate random data for 2023 and 2024
    for i in range(150):
        category = random.choice(list(products.keys()))
        product = random.choice(products[category])
        region = random.choice(regions)
        sales = round(random.uniform(50, 1500), 2)
        
        # Add a bit of seasonality (higher sales in Q4)
        days_offset = random.randint(0, 700) # Dates between Jan 2023 and Nov 2024
        order_date = start_date + timedelta(days=days_offset)
        if order_date.month in [10, 11, 12]:
            sales *= 1.5 
            
        sample_data.append((order_date.strftime('%Y-%m-%d'), product, category, region, round(sales, 2)))
        
    cursor.executemany('''
    INSERT INTO sales (order_date, product, category, region, sales)
    VALUES (?, ?, ?, ?, ?)
    ''', sample_data)
    
    conn.commit()
    conn.close()
    print("Database 'sales.db' created and populated successfully.")

if __name__ == "__main__":
    create_and_populate_db()
