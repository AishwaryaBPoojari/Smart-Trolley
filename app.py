import os
import json
import random
import datetime
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from flask import Flask, render_template, request, jsonify
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas

app = Flask(__name__)

# Email configuration (set these in your environment)
SENDER_EMAIL = os.environ.get("SENDER_EMAIL")
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD")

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
        "weight": "250g",  # Placeholder weight
        "expiry_date": "12/25"  # Placeholder expiry
    }
    shopping_cart.append(cart_item)
    next_cart_item_id += 1

    return {"message": "Product added to cart", "item": cart_item}, 201


def calculate_cart_total():
    """Calculates the total value of the current cart."""
    return sum(item["price"] * item["quantity"] for item in shopping_cart)


def create_receipt_pdf_web():
    """
    Generates a PDF receipt for the current web cart using ReportLab.
    Returns the filename.
    """
    filename = f"web_receipt_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    c = canvas.Canvas(filename, pagesize=letter)

    c.setFont("Helvetica-Bold", 24)
    c.drawString(72, 750, "Smart Trolley Receipt")

    c.setFont("Helvetica", 12)
    c.drawString(72, 730, f"Date: {datetime.date.today().strftime('%B %d, %Y')}")
    c.drawString(72, 715, f"Time: {datetime.datetime.now().strftime('%I:%M:%S %p')}")

    c.setFont("Helvetica-Bold", 14)
    c.drawString(72, 680, "Items Purchased:")

    y_position = 660
    c.setFont("Helvetica", 12)
    for item in shopping_cart:
        line = f"- {item['name']} (x{item['quantity']}): ₹{item['price'] * item['quantity']:.2f}"
        c.drawString(92, y_position, line)
        y_position -= 15

    c.line(72, y_position - 10, 550, y_position - 10)
    y_position -= 25

    total = calculate_cart_total()
    c.setFont("Helvetica-Bold", 16)
    c.drawString(72, y_position, f"Total: ₹{total:.2f}")

    c.save()
    return filename


def send_email_with_pdf(recipient_email, pdf_filename):
    """Sends an email with the given PDF attachment to the customer."""
    if not SENDER_EMAIL or not SENDER_PASSWORD:
        raise RuntimeError("SENDER_EMAIL or SENDER_PASSWORD not configured in environment variables.")

    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = recipient_email
    msg["Subject"] = "Your Smart Trolley Receipt"

    # Attach PDF
    with open(pdf_filename, "rb") as attachment:
        part = MIMEBase("application", "octet-stream")
        part.set_payload(attachment.read())

    encoders.encode_base64(part)
    part.add_header(
        "Content-Disposition",
        f"attachment; filename= {os.path.basename(pdf_filename)}",
    )
    msg.attach(part)

    body = "Thank you for shopping with us! Your PDF receipt is attached."
    msg.attach(MIMEText(body, "plain"))

    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(SENDER_EMAIL, SENDER_PASSWORD)
        server.send_message(msg)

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
    """
    Web payment endpoint.
    Flow:
    1) Frontend shows owner's UPI QR (customer pays via GPay/PhonePe/etc.).
    2) Customer enters the UPI ID they used and their email address.
    3) Backend generates PDF bill for current cart and emails it to customer.
    """
    global shopping_cart
    data = request.get_json() or {}

    upi_id = data.get("upi_id", "").strip()
    customer_email = data.get("email", "").strip()

    if not shopping_cart:
        return jsonify({"error": "Cart is empty"}), 400

    if not upi_id:
        return jsonify({"error": "UPI ID is required to verify the transaction."}), 400

    if not customer_email:
        return jsonify({"error": "Customer email is required to send the bill."}), 400

    # Basic UPI ID sanity check (not real bank verification)
    if "@" not in upi_id:
        return jsonify({"error": "UPI ID appears invalid (missing '@')."}), 400

    try:
        # Create PDF for the current cart
        pdf_filename = create_receipt_pdf_web()

        # Email to customer
        send_email_with_pdf(customer_email, pdf_filename)

        # Remove temporary PDF file
        if os.path.exists(pdf_filename):
            os.remove(pdf_filename)

        # Clear cart only after successful "verification" and emailing
        shopping_cart = []

        return jsonify({
            "message": "Payment verified and receipt emailed successfully.",
            "upi_id": upi_id,
            "email": customer_email
        }), 200
    except Exception as e:
        return jsonify({"error": f"Failed to generate or send receipt: {str(e)}"}), 500

if __name__ == '__main__':
    print("Starting Flask web server...")
    print("Access the application at: http://127.0.0.1:5000/")
    app.run(debug=True, port=5000)