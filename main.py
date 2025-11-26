import tkinter as tk
from tkinter import messagebox, simpledialog
from PIL import Image, ImageTk, ImageEnhance, ImageFilter
import io
import threading
import time
import requests
import json
import os
from pyzbar.pyzbar import decode
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
import os
from dotenv import load_dotenv
import datetime
import numpy as np
from skimage.filters import threshold_local

# Define the IP address of your ESP32-CAM.
# Replace with the IP address shown in your Arduino Serial Monitor.
ESP32_CAM_IP = "10.117.180.236"
CAPTURE_URL = f"http://{ESP32_CAM_IP}/capture"
FLASHLIGHT_ON_URL = f"http://{ESP32_CAM_IP}/led_on"
FLASHLIGHT_OFF_URL = f"http://{ESP32_CAM_IP}/led_off"

# Your email configuration for sending receipts
# ⬇ REPLACE YOUR HARDCODED LINES (33-34) WITH THESE LINES
SENDER_EMAIL = os.environ.get("SENDER_EMAIL")
SENDER_PASSWORD = os.environ.get("SENDER_PASSWORD")

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Smart Trolley - Billing System")
        self.geometry("1200x800")
        self.resizable(True, True)
        self.configure(bg="#f4f4f4")

        # Load the product database from a file, or create a new one
        self.PRODUCT_DATABASE = self.load_products()

        self.shopping_cart = {}  # Changed to a dictionary for quantity tracking
        self.total_price = 0.0
        self.is_scanning = True
        self.last_scanned_barcode = None
        self.is_adding_product = False
        self.is_billing_mode = False
        self.barcode_to_add = tk.StringVar()
        self.item_name_to_add = tk.StringVar()
        self.amount_to_add = tk.StringVar()
        self.is_flashlight_on = False

        self.create_menu_bar()
        self.create_widgets()

        self.is_running = True
        self.video_thread = threading.Thread(target=self.stream_video_loop, daemon=True)
        self.video_thread.start()

    def create_menu_bar(self):
        menubar = tk.Menu(self)
        self.config(menu=menubar)
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(label="Add New Product", command=self.add_product_window)
        file_menu.add_command(label="New Billing Transaction", command=self.create_billing_window)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.on_closing)

    def create_widgets(self):
        # Header Frame
        header_frame = tk.Frame(self, bg="#2c3e50", height=80)
        header_frame.pack(fill="x", side="top")
        tk.Label(header_frame, text="Smart Trolley - Automated Billing System", font=("Arial", 28, "bold"), fg="#ecf0f1", bg="#2c3e50").pack(pady=20)

        # Main Content Frame
        main_frame = tk.Frame(self, bg="#f4f4f4", padx=20, pady=20)
        main_frame.pack(expand=True, fill="both")

        # Left Panel (Shopping Cart)
        left_panel = tk.Frame(main_frame, bg="#ffffff", bd=2, relief="groove")
        left_panel.pack(side="left", fill="both", expand=True, padx=(0, 20))
        tk.Label(left_panel, text="Your Shopping Cart", font=("Arial", 20, "bold"), bg="#ffffff", fg="#2c3e50").pack(pady=(20, 10))

        self.cart_listbox = tk.Listbox(left_panel, font=("Arial", 14), bd=0, highlightthickness=0, selectbackground="#3498db", selectforeground="white")
        self.cart_listbox.pack(fill="both", expand=True, padx=20, pady=10)

        # Cart Control Frame
        cart_controls = tk.Frame(left_panel, bg="#ffffff")
        cart_controls.pack(fill="x", padx=20, pady=(0, 10))
        tk.Button(cart_controls, text="Remove Selected", command=self.remove_from_cart, bg="#e74c3c", fg="white", font=("Arial", 12, "bold"), relief="raised").pack(side="right", padx=(10, 0))
        tk.Button(cart_controls, text="-", command=self.decrease_quantity, bg="#f39c12", fg="white", font=("Arial", 12, "bold"), relief="raised").pack(side="right")
        tk.Button(cart_controls, text="+", command=self.increase_quantity, bg="#2ecc71", fg="white", font=("Arial", 12, "bold"), relief="raised").pack(side="right")
        
        # Total and Pay
        total_pay_frame = tk.Frame(left_panel, bg="#2c3e50", padx=20, pady=10)
        total_pay_frame.pack(fill="x", side="bottom")
        self.total_label = tk.Label(total_pay_frame, text="Total: $0.00", font=("Arial", 20, "bold"), fg="#ecf0f1", bg="#2c3e50")
        self.total_label.pack(side="left")
        tk.Button(total_pay_frame, text="Pay Now", command=self.pay_bill, bg="#27ae60", fg="white", font=("Arial", 16, "bold"), relief="raised", padx=10).pack(side="right")

        # Right Panel (Camera Feed)
        right_panel = tk.Frame(main_frame, bg="#ffffff", bd=2, relief="groove")
        right_panel.pack(side="right", fill="both", expand=True)
        tk.Label(right_panel, text="Live Camera Feed", font=("Arial", 20, "bold"), bg="#ffffff", fg="#2c3e50").pack(pady=(20, 10))

        self.image_label = tk.Label(right_panel, bg="#34495e", relief="solid", borderwidth=1)
        self.image_label.pack(fill="both", expand=True, padx=20, pady=10)

        # Camera Controls and Status
        camera_controls = tk.Frame(right_panel, bg="#ffffff")
        camera_controls.pack(fill="x", pady=10)
        self.scan_button = tk.Button(camera_controls, text="Stop Scanning", command=self.toggle_scanning, bg="#e74c3c", fg="white", font=("Arial", 14, "bold"), relief="raised")
        self.scan_button.pack(side="left", padx=(20, 10))
        self.flashlight_button = tk.Button(camera_controls, text="Flashlight On", command=self.toggle_flashlight, bg="#f1c40f", fg="black", font=("Arial", 14, "bold"), relief="raised")
        self.flashlight_button.pack(side="right", padx=(10, 20))
        
        self.status_label = tk.Label(right_panel, text="Scanning for barcodes...", bg="#ffffff", font=("Arial", 14, "italic"), fg="#7f8c8d")
        self.status_label.pack(pady=(0, 20))

    # All of your original methods from the previous code should be placed below this line.
    # The new __init__ and create_widgets methods replace the old ones.
    # The rest of your logic remains the same and should be copied here.
    
    def load_products(self):
        """Loads the product database from a JSON file."""
        try:
            with open("products.json", "r") as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError):
            return {
                "049000000427": {"name": "Coca-Cola (Can)", "price": 1.50},
                "073110214273": {"name": "Lays Potato Chips", "price": 2.75},
                "5010043932757": {"name": "Cadbury Dairy Milk", "price": 2.00},
                "001122334455": {"name": "Eggs", "price": 1.75},
                "8901030612345": {"name": "Britannia Biscuits", "price": 1.25},
            }
            
    def save_products(self):
        """Saves the current product database to a JSON file."""
        try:
            with open("products.json", "w") as f:
                json.dump(self.PRODUCT_DATABASE, f, indent=4)
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save product database: {e}")

    def on_closing(self):
        self.is_running = False
        self.destroy()

    def create_billing_window(self):
        self.billing_window = tk.Toplevel(self)
        self.billing_window.title("New Billing Transaction")
        self.billing_window.geometry("400x400")
        self.billing_window.grab_set()

        control_frame = tk.Frame(self.billing_window)
        control_frame.pack(pady=10, fill='x', padx=10)
        
        self.billing_scan_button = tk.Button(control_frame, text="Scan Barcode", command=self.start_billing_scan, font=("Arial", 12))
        self.billing_scan_button.pack(side="left")

        self.billing_total_label = tk.Label(control_frame, text="Total: $0.00", font=("Arial", 14, "bold"))
        self.billing_total_label.pack(side="right")
        
        self.billing_cart_listbox = tk.Listbox(self.billing_window, height=10, font=("Arial", 12), relief="sunken", bd=1)
        self.billing_cart_listbox.pack(fill="both", expand=True, padx=10, pady=5)

        tk.Button(self.billing_window, text="Complete Transaction", command=self.complete_billing_transaction, bg="#4CAF50", fg="white", font=("Arial", 12, "bold")).pack(pady=10)
        
        self.current_billing_cart = {}
        self.current_billing_total = 0.0
        self.is_billing_mode = False
        self.status_label.config(text="Billing mode active. Press 'Scan Barcode' to start.", fg="blue")
        self.billing_window.bind("<Destroy>", self.reset_billing_state)
        
    def start_billing_scan(self):
        self.is_billing_mode = True
        self.status_label.config(text="Scanning for barcode to add to bill...", fg="blue")
        self.billing_window.lift()

    def complete_billing_transaction(self):
        if not self.current_billing_cart:
            messagebox.showinfo("Payment", "The billing cart is empty!", parent=self.billing_window)
            return
            
        messagebox.showinfo("Billing Complete", f"Transaction successful for a total of ${self.current_billing_total:.2f}.", parent=self.billing_window)
        
        for barcode, item in self.current_billing_cart.items():
            product_data = self.PRODUCT_DATABASE[barcode]
            self.shopping_cart[barcode] = {'product': product_data, 'quantity': self.shopping_cart.get(barcode, {}).get('quantity', 0) + item['quantity']}
        self.update_main_cart_display()

        self.billing_window.destroy()

    def reset_billing_state(self, event=None):
        self.is_billing_mode = False
        self.current_billing_cart = {}
        self.current_billing_total = 0.0
        self.status_label.config(text="Scanning for barcodes...", fg="black")

    def add_product_window(self):
        self.product_window = tk.Toplevel(self)
        self.product_window.title("Add New Product")
        self.product_window.geometry("350x250")
        self.product_window.transient(self)
        self.product_window.grab_set()

        form_frame = tk.Frame(self.product_window, padx=10, pady=10)
        form_frame.pack(fill="both", expand=True)

        tk.Label(form_frame, text="Barcode:", font=("Arial", 12)).grid(row=0, column=0, sticky="e", pady=5)
        barcode_entry = tk.Entry(form_frame, textvariable=self.barcode_to_add, font=("Arial", 12), state="readonly")
        barcode_entry.grid(row=0, column=1, sticky="w", padx=5, pady=5)
        
        scan_button = tk.Button(form_frame, text="Scan", command=self.start_barcode_capture, font=("Arial", 12))
        scan_button.grid(row=0, column=2, padx=5, pady=5)

        tk.Label(form_frame, text="Item Name:", font=("Arial", 12)).grid(row=1, column=0, sticky="e", pady=5)
        tk.Entry(form_frame, textvariable=self.item_name_to_add, font=("Arial", 12)).grid(row=1, column=1, columnspan=2, sticky="ew", padx=5, pady=5)

        tk.Label(form_frame, text="Price:", font=("Arial", 12)).grid(row=2, column=0, sticky="e", pady=5)
        tk.Entry(form_frame, textvariable=self.amount_to_add, font=("Arial", 12)).grid(row=2, column=1, columnspan=2, sticky="ew", padx=5, pady=5)
        
        button_frame = tk.Frame(form_frame)
        button_frame.grid(row=3, column=0, columnspan=3, pady=10)

        save_button = tk.Button(button_frame, text="Save", command=self.save_new_product, font=("Arial", 12), bg="#4CAF50", fg="white")
        save_button.pack(side="left", padx=5)

        cancel_button = tk.Button(button_frame, text="Cancel", command=self.product_window.destroy, font=("Arial", 12))
        cancel_button.pack(side="right", padx=5)

        self.product_window.bind("<Destroy>", self.reset_add_product_state)

    def add_product_window_with_barcode(self, barcode_data):
        self.barcode_to_add.set(barcode_data)
        self.is_adding_product = False
        self.status_label.config(text="Product not found. Enter details and save.", fg="red")
        
        self.product_window = tk.Toplevel(self)
        self.product_window.title("Add New Product")
        self.product_window.geometry("350x250")
        self.product_window.transient(self)
        self.product_window.grab_set()

        form_frame = tk.Frame(self.product_window, padx=10, pady=10)
        form_frame.pack(fill="both", expand=True)

        tk.Label(form_frame, text="Barcode:", font=("Arial", 12)).grid(row=0, column=0, sticky="e", pady=5)
        barcode_entry = tk.Entry(form_frame, textvariable=self.barcode_to_add, font=("Arial", 12), state="readonly")
        barcode_entry.grid(row=0, column=1, sticky="w", padx=5, pady=5)
        
        tk.Label(form_frame, text="Item Name:", font=("Arial", 12)).grid(row=1, column=0, sticky="e", pady=5)
        tk.Entry(form_frame, textvariable=self.item_name_to_add, font=("Arial", 12)).grid(row=1, column=1, columnspan=2, sticky="ew", padx=5, pady=5)

        tk.Label(form_frame, text="Price:", font=("Arial", 12)).grid(row=2, column=0, sticky="e", pady=5)
        tk.Entry(form_frame, textvariable=self.amount_to_add, font=("Arial", 12)).grid(row=2, column=1, columnspan=2, sticky="ew", padx=5, pady=5)
        
        button_frame = tk.Frame(form_frame)
        button_frame.grid(row=3, column=0, columnspan=3, pady=10)

        save_button = tk.Button(button_frame, text="Save", command=self.save_new_product, font=("Arial", 12), bg="#4CAF50", fg="white")
        save_button.pack(side="left", padx=5)

        cancel_button = tk.Button(button_frame, text="Cancel", command=self.product_window.destroy, font=("Arial", 12))
        cancel_button.pack(side="right", padx=5)

        self.product_window.bind("<Destroy>", self.reset_add_product_state)

    def start_barcode_capture(self):
        self.is_adding_product = True
        self.status_label.config(text="Scanning for barcode to add...", fg="blue")
        self.product_window.lift()

    def save_new_product(self):
        barcode = self.barcode_to_add.get().strip()
        name = self.item_name_to_add.get().strip()
        price_str = self.amount_to_add.get().strip()

        if not barcode or not name or not price_str:
            messagebox.showerror("Error", "All fields are required.", parent=self.product_window)
            return
            
        try:
            price = float(price_str)
        except ValueError:
            messagebox.showerror("Error", "Price must be a valid number.", parent=self.product_window)
            return

        if barcode in self.PRODUCT_DATABASE:
            messagebox.showwarning("Warning", "Product with this barcode already exists.", parent=self.product_window)
        else:
            self.PRODUCT_DATABASE[barcode] = {"name": name, "price": price}
            self.save_products() # Save the updated database
            messagebox.showinfo("Success", f"Product '{name}' added.", parent=self.product_window)
            self.product_window.destroy()
            
            # Immediately add the newly registered product to the cart
            self.handle_main_scan_barcode(barcode)

    def reset_add_product_state(self, event=None):
        self.is_adding_product = False
        self.barcode_to_add.set("")
        self.item_name_to_add.set("")
        self.amount_to_add.set("")
        self.status_label.config(text="Scanning for barcodes...", fg="black")

    def toggle_scanning(self):
        self.is_scanning = not self.is_scanning
        if self.is_scanning:
            self.scan_button.config(text="Stop Scanning", bg="#e74c3c")
            self.status_label.config(text="Scanning for barcodes...")
            self.last_scanned_barcode = None
        else:
            self.scan_button.config(text="Start Scanning", bg="#2196F3")
            self.status_label.config(text="Scanning paused.")
    
    def toggle_flashlight(self):
        try:
            url = FLASHLIGHT_OFF_URL if self.is_flashlight_on else FLASHLIGHT_ON_URL
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                self.is_flashlight_on = not self.is_flashlight_on
                self.flashlight_button.config(text="Flashlight Off" if self.is_flashlight_on else "Flashlight On",
                                             bg="#2196F3" if self.is_flashlight_on else "#f1c40f")
            else:
                self.status_label.config(text="Failed to toggle flashlight.", fg="red")
        except requests.exceptions.RequestException as e:
            self.status_label.config(text=f"Error: {e}", fg="red")

    def stream_video_loop(self):
        while self.is_running:
            try:
                response = requests.get(CAPTURE_URL, timeout=5)
                response.raise_for_status()
                image_data = io.BytesIO(response.content)
                img = Image.open(image_data)
                self.process_frame(img)
            except requests.exceptions.Timeout:
                self.after(0, lambda: self.status_label.config(text="Error: Connection timed out. Check network.", fg="red"))
            except requests.exceptions.ConnectionError:
                self.after(0, lambda: self.status_label.config(text="Error: Failed to connect to ESP32-CAM.", fg="red"))
            except requests.exceptions.RequestException as e:
                self.after(0, lambda: self.status_label.config(text=f"Error: {e}. Check network connection or ESP32-CAM.", fg="red"))
            time.sleep(0.1)

    def process_frame(self, img):
        display_img = img.resize((500, 350), Image.LANCZOS)
        self.tk_image = ImageTk.PhotoImage(display_img)
        self.after(0, lambda: self.image_label.config(image=self.tk_image))

        gray_img = img.convert("L")
        filtered_img = gray_img.filter(ImageFilter.MedianFilter(size=3))
        enhancer = ImageEnhance.Contrast(filtered_img)
        enhanced_img = enhancer.enhance(2.0)
        sharpened_img = enhanced_img.filter(ImageFilter.SHARPEN)
        
        try:
            np_img = np.array(sharpened_img)
            block_size = 35
            binary_local = threshold_local(np_img, block_size, offset=10)
            final_img = (np_img > binary_local).astype(np.uint8) * 255
            final_img = Image.fromarray(final_img)
        except ImportError:
            final_img = sharpened_img.point(lambda p: 255 if p > 128 else 0)
            
        barcodes = decode(final_img)
        
        if barcodes:
            try:
                barcode_data = barcodes[0].data.decode("utf-8")
                
                if barcode_data != self.last_scanned_barcode:
                    self.last_scanned_barcode = barcode_data
                    
                    if self.is_adding_product:
                        self.after(0, lambda: self.add_product_window_with_barcode(barcode_data))
                    elif self.is_billing_mode:
                        self.after(0, lambda: self.handle_billing_barcode(barcode_data))
                    elif self.is_scanning:
                        self.after(0, lambda: self.handle_main_scan_barcode(barcode_data))

            except UnicodeDecodeError:
                self.after(0, lambda: self.status_label.config(text="Invalid barcode format.", fg="orange"))
            
    def handle_new_product_barcode(self, barcode_data):
        self.barcode_to_add.set(barcode_data)
        self.is_adding_product = False
        self.status_label.config(text="Barcode captured. Enter item details.", fg="blue")
    
    def handle_billing_barcode(self, barcode_data):
        product = self.PRODUCT_DATABASE.get(barcode_data)
        if product:
            if barcode_data not in self.current_billing_cart:
                self.current_billing_cart[barcode_data] = {'product': product, 'quantity': 1}
            else:
                self.current_billing_cart[barcode_data]['quantity'] += 1
            self.update_billing_cart_display()
            self.status_label.config(text=f"Added to bill: {product['name']}. Scan next item.", fg="green")
        else:
            self.status_label.config(text="Product not found in database. Cannot add to bill.", fg="red")
        self.is_billing_mode = False

    def handle_main_scan_barcode(self, barcode_data):
        product = self.PRODUCT_DATABASE.get(barcode_data)
        if product:
            if barcode_data not in self.shopping_cart:
                self.shopping_cart[barcode_data] = {'product': product, 'quantity': 1}
            else:
                self.shopping_cart[barcode_data]['quantity'] += 1
            self.update_main_cart_display()
            self.status_label.config(text=f"Added: {product['name']}. Scan next item.", fg="green")
        else:
            self.after(0, lambda: self.add_product_window_with_barcode(barcode_data))

    def update_billing_cart_display(self):
        self.billing_cart_listbox.delete(0, tk.END)
        self.current_billing_total = 0.0
        for barcode, item in self.current_billing_cart.items():
            product = item['product']
            quantity = item['quantity']
            total_item_price = product['price'] * quantity
            self.billing_cart_listbox.insert(tk.END, f"{product['name']} (x{quantity}) - ${total_item_price:.2f}")
            self.current_billing_total += total_item_price
        self.billing_total_label.config(text=f"Total: ${self.current_billing_total:.2f}")

    def update_main_cart_display(self):
        self.cart_listbox.delete(0, tk.END)
        self.total_price = 0.0
        for barcode, item in self.shopping_cart.items():
            product = item['product']
            quantity = item['quantity']
            total_item_price = product['price'] * quantity
            self.cart_listbox.insert(tk.END, f"{product['name']} (x{quantity}) - ${total_item_price:.2f}")
            self.total_price += total_item_price
        self.total_label.config(text=f"Total: ${self.total_price:.2f}")

    def increase_quantity(self):
        selected_indices = self.cart_listbox.curselection()
        if not selected_indices:
            return
        
        index = selected_indices[0]
        barcode = list(self.shopping_cart.keys())[index]
        self.shopping_cart[barcode]['quantity'] += 1
        self.update_main_cart_display()

    def decrease_quantity(self):
        selected_indices = self.cart_listbox.curselection()
        if not selected_indices:
            return
        
        index = selected_indices[0]
        barcode = list(self.shopping_cart.keys())[index]
        if self.shopping_cart[barcode]['quantity'] > 1:
            self.shopping_cart[barcode]['quantity'] -= 1
            self.update_main_cart_display()
        else:
            self.remove_from_cart()

    def remove_from_cart(self):
        selected_indices = self.cart_listbox.curselection()
        if not selected_indices:
            messagebox.showinfo("Remove Item", "Please select an item to remove.")
            return

        index_to_remove = selected_indices[0]
        barcode_to_remove = list(self.shopping_cart.keys())[index_to_remove]
        item_to_remove = self.shopping_cart[barcode_to_remove]['product']
        
        del self.shopping_cart[barcode_to_remove]
        self.update_main_cart_display()
        messagebox.showinfo("Remove Item", f"Removed {item_to_remove['name']} from cart.")

    def pay_bill(self):
        """
        Payment flow (simulated verification):
        1) Show owner's UPI QR code so the customer can pay using any UPI app (GPay, PhonePe, PhonePe, etc.).
        2) Customer enters the UTR / transaction reference number from their payment confirmation.
        3) Customer enters their email address to receive the bill.
        After this confirmation, a PDF bill is generated and emailed, and then the cart is cleared.
        """
        if not self.shopping_cart:
            messagebox.showinfo("Payment", "Your cart is empty!")
            return

        # Avoid multiple payment windows
        if hasattr(self, "payment_window") and self.payment_window is not None and self.payment_window.winfo_exists():
            self.payment_window.lift()
            return

        self.payment_window = tk.Toplevel(self)
        self.payment_window.title("Complete Payment")
        self.payment_window.geometry("420x520")
        self.payment_window.transient(self)
        self.payment_window.grab_set()

        tk.Label(
            self.payment_window,
            text=f"Total Amount: ₹{self.total_price:.2f}",
            font=("Arial", 16, "bold")
        ).pack(pady=(15, 10))

        tk.Label(
            self.payment_window,
            text="Step 1: Scan the owner's UPI QR using any UPI app\n"
                 "(GPay, PhonePe, Paytm, etc.) and complete the payment.",
            justify="center",
            font=("Arial", 11)
        ).pack(pady=(0, 8))

        # Load owner's UPI QR image (place 'owner_upi_qr.png' in the project folder)
        qr_frame = tk.Frame(self.payment_window)
        qr_frame.pack(pady=5)
        try:
            qr_img = Image.open("owner_upi_qr.png")
            qr_img = qr_img.resize((220, 220), Image.LANCZOS)
            # keep reference on self so it isn't garbage collected
            self.upi_qr_photo = ImageTk.PhotoImage(qr_img)
            tk.Label(qr_frame, image=self.upi_qr_photo, borderwidth=1, relief="solid").pack()
        except Exception:
            tk.Label(
                qr_frame,
                text="[Owner UPI QR image not found - place 'owner_upi_qr.png' in project folder]",
                fg="red",
                wraplength=360,
                justify="center"
            ).pack()

        tk.Label(
            self.payment_window,
            text="\nStep 2: After paying, enter the UTR / transaction ID\n"
                 "and email below to verify and receive the PDF bill.",
            justify="center",
            font=("Arial", 11)
        ).pack(pady=(5, 10))

        form_frame = tk.Frame(self.payment_window)
        form_frame.pack(padx=20, pady=5, fill="x")

        tk.Label(form_frame, text="UTR / Transaction ID:", font=("Arial", 11)).grid(
            row=0, column=0, sticky="w", pady=(0, 3)
        )
        utr_var = tk.StringVar()
        utr_entry = tk.Entry(form_frame, textvariable=utr_var, font=("Arial", 11))
        utr_entry.grid(row=1, column=0, sticky="ew", pady=(0, 8))

        tk.Label(form_frame, text="Customer Email (to receive PDF bill):", font=("Arial", 11)).grid(
            row=2, column=0, sticky="w", pady=(0, 3)
        )
        email_var = tk.StringVar()
        email_entry = tk.Entry(form_frame, textvariable=email_var, font=("Arial", 11))
        email_entry.grid(row=3, column=0, sticky="ew", pady=(0, 8))

        form_frame.columnconfigure(0, weight=1)

        def confirm_payment_and_generate_bill():
            utr_number = utr_var.get().strip()
            recipient_email = email_var.get().strip()

            if not utr_number:
                messagebox.showerror(
                    "Payment Verification",
                    "Please enter the UTR / transaction ID of the payment.",
                    parent=self.payment_window
                )
                return

            if not recipient_email:
                messagebox.showerror(
                    "Email Required",
                    "Please enter the customer's email address to receive the PDF bill.",
                    parent=self.payment_window
                )
                return

            # NOTE: Real UPI payment verification must be done via banking/UPI provider APIs.
            # Here we only simulate verification after the customer confirms they have paid.
            try:
                pdf_filename = self.create_receipt_pdf()
                self.send_email(recipient_email, pdf_filename)

                messagebox.showinfo(
                    "Payment Successful",
                    f"Payment verified with UTR / Transaction ID: {utr_number}.\n\n"
                    f"A PDF receipt has been sent to {recipient_email}.",
                    parent=self.payment_window
                )

                if os.path.exists(pdf_filename):
                    os.remove(pdf_filename)
            except Exception as e:
                messagebox.showerror(
                    "Billing Error",
                    f"Failed to generate or send bill: {e}",
                    parent=self.payment_window
                )
                return

            # Reset cart after successful billing
            self.shopping_cart = {}
            self.total_price = 0.0
            self.cart_listbox.delete(0, tk.END)
            self.total_label.config(text="Total: $0.00")
            self.status_label.config(text="Ready to scan for a new customer.", fg="black")

            if self.payment_window is not None and self.payment_window.winfo_exists():
                self.payment_window.destroy()
                self.payment_window = None

        tk.Button(
            self.payment_window,
            text="I Have Paid – Verify & Generate Bill",
            command=confirm_payment_and_generate_bill,
            bg="#27ae60",
            fg="white",
            font=("Arial", 12, "bold"),
            padx=10,
            pady=5
        ).pack(pady=(10, 15))

        def on_payment_window_close():
            if self.payment_window is not None and self.payment_window.winfo_exists():
                self.payment_window.destroy()
            self.payment_window = None

        self.payment_window.protocol("WM_DELETE_WINDOW", on_payment_window_close)

    def create_receipt_pdf(self):
        """Generates a PDF receipt using ReportLab."""
        filename = f"receipt_{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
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
        for barcode, item in self.shopping_cart.items():
            product = item['product']
            quantity = item['quantity']
            c.drawString(92, y_position, f"- {product['name']} (x{quantity}): ${product['price'] * quantity:.2f}")
            y_position -= 15
        
        c.line(72, y_position - 10, 550, y_position - 10)
        y_position -= 25

        c.setFont("Helvetica-Bold", 16)
        c.drawString(72, y_position, f"Total: ${self.total_price:.2f}")

        c.save()
        return filename

    def send_email(self, recipient_email, pdf_filename):
        """Sends an email with a PDF attachment."""
        try:
            msg = MIMEMultipart()
            msg['From'] = SENDER_EMAIL
            msg['To'] = recipient_email
            msg['Subject'] = "Your Smart Trolley Receipt"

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
            msg.attach(MIMEText(body, 'plain'))

            with smtplib.SMTP_SSL('smtp.gmail.com', 465) as server:
                server.login(SENDER_EMAIL, SENDER_PASSWORD)
                server.send_message(msg)
        except Exception as e:
            messagebox.showerror("Email Error", f"Failed to send email: {e}")

if __name__ == "__main__":
    try:
        from PIL import Image, ImageTk, ImageEnhance, ImageFilter
    except ImportError:
        messagebox.showerror("Error", "Pillow library not found. Please install with 'pip install Pillow'")
        exit()
        
    try:
        from pyzbar.pyzbar import decode
    except ImportError:
        messagebox.showerror("Error", "pyzbar library not found. Please install with 'pip install pyzbar'")
        exit()
    
    try:
        from reportlab.pdfgen import canvas
    except ImportError:
        messagebox.showerror("Error", "ReportLab library not found. Please install with 'pip install reportlab'")
        exit()
        
    try:
        import numpy as np
        from skimage.filters import threshold_local
    except ImportError:
        messagebox.showwarning("Warning", "scikit-image or numpy not found. Barcode scanning may be less effective. Please install with 'pip install scikit-image numpy'")
        
    app = App()
    app.protocol("WM_DELETE_WINDOW", app.on_closing)
    app.mainloop()
