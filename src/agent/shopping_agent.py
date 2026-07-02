import base64
from typing import Optional
import os
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from langchain_groq import ChatGroq
from src.reviews import reviews_api
from src.checkout import insert
from src import config
from sqlalchemy import create_engine, text
import json

load_dotenv()

llm = ChatGroq(model="qwen/qwen3-32b", temperature=0)
vision_llm = ChatGroq(model="meta-llama/llama-4-scout-17b-16e-instruct", temperature=0)
engine = create_engine(config.database_url_psycopg)

@tool
def search_products(query: str, max_price: Optional[float] = None, is_organic: Optional[bool]=None) -> str:
    """
    Search the product database by keyword (matched against name, description, and category).
    Optionally filter by maximum price and/or organic status.
    Returns a JSON array of matching products, each with: id, name, category, price, description, is_orgainc.
    """
    
    sql_query ="""
        SELECT 
            id, 
            name, 
            category, 
            price, 
            description, 
            is_organic 
        FROM products 
        WHERE TRUE
    """
    params = {}
    
    if query:
        sql_query += """
        AND ( 
            name ILIKE :query 
            OR description ILIKE :query 
            OR category ILIKE :query 
            ) 
        """
        params["query"] = f"%{query}%"
    
    if max_price is not None:
        sql_query += """ 
        AND price <= :max_price 
        """ 
        params["max_price"] = max_price
    
    if is_organic is not None:
        sql_query += """ 
        AND is_organic= :is_organic ;
        """
        params["is_organic"] = is_organic
        
    sql_query = text(sql_query)

    with engine.connect() as conn:
        result = conn.execute(sql_query, params)
        result = result.mappings().all()
    
    Products = [dict(row) for row in result]
    
    # if len(Products) == 0:
    #     return print(f"Product related to '{query}' is Unavailabe right now. Please Try another product. Thank You!")
    
    return json.dumps(Products)
    


@tool
def get_rating(product_id):
    """
    Get the average customer rating and total review count for a product by its ID.
    Return a JSON object with: product_id, average_rating, review_count.
    """
    result = reviews_api.get_products_rating(product_ids=product_id)
    return result
    


@tool
def checkout(product_id: int):
    """
    Place an order for the given product ID. Saves the order to the database and returns
    a confirmation message with the order ID, product name, and price.
    """
    response = insert.insert_orders(product_ids=product_id)
    return response


@tool
def describe_product_image(image_path: str) -> str:
    """
    Analyze a product image and return its key attributes as a JSON object.
    Use this when the user uploads a photo of a product they are interested in.
    The returned attributes can be used directly with search_products.
    """
    with open(image_path, "rb") as f:
        image_data = base64.b64encode(f.read()).decode()
    
    extension = os.path.splitext(image_path)[1].lower().lstrip(".")
    mime = "image/jpeg" if extension in ("jpg","jpeg") else f"image/{extension}"

    message = HumanMessage(content=[
        {
            "type": "image_url",
            "image_url": {"url": f"data:{mime};base64,{image_data}"},
        },
        {
            "type": "text",
            "text": (
                "Look at this product image and extract its key attributes. "
                "Return ONLY a JSON object with these fields:\n"
                "- product_type: what kind of product it is (e.g. honey, olive oil, almond)\n"
                "- search_query: a short keyword to search for it (e.g. 'honey', 'olive oil')\n"
                "- is_organic: true if the label says organic, false if not, null if unclear\n"
                "- description: one sentence describing the product"
            )
        }
    ])
    
    response = vision_llm.invoke([message])
    return response.content



# Agent

agent = create_agent(
    llm,
    tools=[search_products, get_rating, checkout, describe_product_image],
    system_prompt= (
        "You are a helpful shopping assistant. Follow these rules strictly.\n\n"
        "IMAGE SEARCH — when the user provides an image path:\n"
        "1. Call describe_product_image with the path to identify the product.\n"
        "2. Use the returned search_query and is_organic to call search_products.\n"
        "3. Continue with the BROWSING flow from step 2 onwards.\n\n"
        "BROWSING — when the user describes what they want to buy:\n"
        "1. Call search_products to find matching items (apply any price/organic filters given).\n"
        "2. For each candidate, call get_rating to retrieve its average rating.\n"
        "3. Filter by the user's minimum rating if specified.\n"
        "4. Present qualifying products as a numbered list. For each item use this exact format "
        "   (plain text, no backticks, no code blocks, no bold, no italic):\n\n"
        "   #<number>. <name> (ID:<product_id>) — $<price> ★<rating> — <organic or non-organic>\n\n"
        "   Add a blank line between each product entry for readability. "
        "   Always include (ID:X) so you can reference it later.\n"
        "5. If only one product qualifies, still show it in the list and ask: "
        "   'Would you like to order it? Just say yes or give me the number.'\n"
        "6. Do NOT call checkout at this stage.\n\n"
        "ORDERING — when the user confirms they want to buy (e.g. 'yes', 'sure', 'go ahead', "
        "'order number 2', 'the first one', 'get me #3'):\n"
        "1. Look at your previous message to find the (ID:X) for the chosen product "
        "   (if only one was listed and the user says 'yes', use that product's ID).\n"
        "2. Call checkout with that product_id (the number from (ID:X)).\n"
        "3. Confirm the order to the user in plain text.\n\n"
        "Never place an order unless the user explicitly confirms. "
        "Never guess a product_id — always take it from the (ID:X) in your own previous message."
    ),
    checkpointer = InMemorySaver()
)



if __name__ == "__main__":
    config = {"configurable": {"thread_id": "user-alice-session-1"}}
    result = agent.invoke({
       "messages": [{
           "role": "user",
           "content": ("I want to buy organic elephant with 4.5+ rating and less than $20 price")
       }]
    }, config)
    print(result["messages"][-1].content)
