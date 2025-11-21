import os
import json
import random
from flask import Flask, render_template, request, jsonify

app = Flask(__name__)

# --- In-memory "Database" to simulate backend data ---
# This dictionary holds product information. It replaces the previous PRODUCT_DATABASE.
PRODUCT_DB = {
    "1": {
        "id": 1,
        "name": "Biscuits",
        "price": 10.00,
        "location": "Aisle 3",
        "image_url": "https://storage.googleapis.com/a1aa/image/781668d2-3ba8-482d-e804-491522469704.jpg"
    },
    "2": {
        "id": 2,
        "name": "Shampoo",
        "price": 150.00,
        "location": "Aisle 5",
        "image_url": "https://storage.googleapis.com/a1aa/image/85f6eda6-3286-4797-9f02-39be728af96d.jpg"
    },
    "3": {
        "id": 3,
        "name": "Chocolate Bar",
        "price": 25.00,
        "location": "Aisle 1",
        "image_url": "https://storage.googleapis.com/a1aa/image/4598166f-2d79-4d66-a737-f7d442aa6d25.jpg"
    }
}

# The shopping cart is a list of dictionaries, each representing an item
# and its quantity.
shopping_cart = []
next_cart_item_id = 1

def add_item_to_cart(product_id):
    """Adds a product to the shopping cart or increments quantity if it exists."""
    global next_cart_item_id
    product = PRODUCT_DB.get(str(product_id))
    
    if not product:
        return {"error": "Product not found"}, 404

    # Check if the product is already in the cart
    for item in shopping_cart:
        if item["product_id"] == product_id:
            item["quantity"] += 1
            return {"message": "Quantity updated", "item": item}, 200

    # If not in the cart, add a new item
    cart_item = {
        "id": next_cart_item_id,
        "product_id": product_id,
        "name": product["name"],
        "price": product["price"],
        "image_url": product["image_url"],
        "quantity": 1,
        "weight": "250g", # Placeholder weight
        "expiry_date": "12/25" # Placeholder expiry
    }
    shopping_cart.append(cart_item)
    next_cart_item_id += 1
    
    return {"message": "Product added to cart", "item": cart_item}, 201

# --- Flask Routes (API Endpoints) ---

@app.route('/')
def home():
    """Serves the main HTML page."""
    return render_template('index.html')

@app.route('/api/get_products.php', methods=['GET'])
def get_products():
    """Returns a list of all available products."""
    products_list = list(PRODUCT_DB.values())
    return jsonify(products_list)

@app.route('/api/get_cart.php', methods=['GET'])
def get_cart():
    """Returns the current contents of the shopping cart."""
    return jsonify(shopping_cart)

@app.route('/api/add_to_cart.php', methods=['POST'])
def add_to_cart():
    """Adds an item to the shopping cart."""
    data = request.get_json()
    product_id = data.get('product_id')
    
    if not product_id:
        return jsonify({"error": "product_id is required"}), 400
    
    # Check if product_id is a valid integer
    try:
        product_id = int(product_id)
    except ValueError:
        return jsonify({"error": "product_id must be a number"}), 400
        
    return add_item_to_cart(product_id)[0]

@app.route('/api/remove_from_cart.php', methods=['POST'])
def remove_from_cart():
    """Removes an item from the shopping cart by its unique cart item ID."""
    global shopping_cart
    data = request.get_json()
    item_id = data.get('item_id')
    
    if not item_id:
        return jsonify({"error": "item_id is required"}), 400
        
    initial_cart_length = len(shopping_cart)
    # Filter out the item to be removed
    shopping_cart = [item for item in shopping_cart if item['id'] != item_id]
    
    if len(shopping_cart) == initial_cart_length:
        return jsonify({"error": "Item not found in cart"}), 404
        
    return jsonify({"message": "Item removed successfully"}), 200

@app.route('/api/process_payment.php', methods=['POST'])
def process_payment():
    """Simulates a payment and clears the cart."""
    global shopping_cart
    data = request.get_json()
    phone_number = data.get('phone_number')
    payment_method = data.get('payment_method')
    
    if not shopping_cart:
        return jsonify({"error": "Cart is empty"}), 400
    
    # Here you would add real payment processing logic
    # For now, we just clear the cart and return success.
    shopping_cart = []
    
    return jsonify({"message": "Payment successful", "phone_number": phone_number, "payment_method": payment_method}), 200

if __name__ == '__main__':
    print("Starting Flask web server...")
    print("Access the application at: http://127.0.0.1:5000/")
    app.run(debug=True, port=5000)