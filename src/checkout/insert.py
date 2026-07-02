import json
from sqlalchemy import create_engine, text
from src import config

def insert_orders(product_ids: int | list):
    """
    Place an order for the given product ID. Saves the order to the database and returns
    a confirmation message with the order ID, product name, and price.
    """
    engine = create_engine(config.database_url_psycopg)
    
    # If a single integer is passed, convert it to a list
    if isinstance(product_ids, int):
        product_ids = [product_ids]
        
    select_query = text("""
        SELECT
            id,
            name,
            price
        FROM products
        WHERE id = ANY(:product_ids)
        """)

    with engine.connect() as conn:
        result = conn.execute(select_query, {"product_ids": product_ids})
        result = result.mappings().all()
        products = [dict(row) for row in result]
        
    if not products:
        return f"Opps! Product with ID {product_ids} not found. Please try with another product ID, Thank You!"
        
    # print("Retrieved Products Details: ",products)

    
    insert_query = text("""
    INSERT INTO orders (product_id, product_name, price) 
    VALUES (:product_id, :product_name, :price)
    RETURNING order_id
    """)
    
    confirmations = []
    
    with engine.begin() as conn:
        for product in products:
            order_id = conn.execute(
                insert_query,
                {
                    "product_id": product["id"],
                    "product_name": product["name"],
                    "price": product["price"]
                }
            ).scalar_one()
            
            confirmations.append({
                "order_id": order_id,
                "product_id": product["id"],
                "product_name": product["name"],
                "price": product["price"]
            })

    return confirmations

if __name__ == "__main__":
    print(insert_orders([3,5,9]))
