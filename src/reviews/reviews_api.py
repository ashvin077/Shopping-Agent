import json

from sqlalchemy import create_engine, text
from src import config

# def get_product_rating(product_id: int):
#     from sqlalchemy import create_engine

#     postgres_engine = create_engine(config.database_url)
#     query = f"SELECT AVG(rating) as AVG_Rating_Of_Product_id_{product_id}, COUNT(rating) as total_reviews_count FROM reviews WHERE product_id = {product_id}"
#     rating_data = pd.read_sql(query, postgres_engine)
#     return rating_data

# print(get_product_rating(1))


def get_products_rating(product_ids: list | int):
    
    # If a single integer is passed, convert it to a list
    if isinstance(product_ids, int):
        product_ids = [product_ids]

    engine = create_engine(config.database_url_psycopg)

    query = text("""
        SELECT
            product_id,
            CAST(ROUND(AVG(rating)::numeric, 2) AS float) AS avg_rating,
            COUNT(rating) AS reviews_count
        FROM reviews
        WHERE product_id = ANY(:product_ids)
        GROUP BY product_id;
        """)

    with engine.connect() as conn:
        result = conn.execute(query, {"product_ids": product_ids})
        result = result.mappings().all()
        
    Products = [dict(row) for row in result]
    return json.dumps(Products)



if __name__ == "__main__":
    print(get_products_rating(product_ids=[1,3,8]))
