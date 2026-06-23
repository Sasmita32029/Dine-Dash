from datetime import datetime
import sqlite3

from flask import Flask, flash, redirect, render_template, request, session, url_for


app = Flask(__name__)
app.secret_key = "dine-dash-secret-key"
DATABASE = "database.db"


def get_db_connection():
    """Create a database connection and return rows like dictionaries."""
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    return connection


def init_db():
    """Create tables and insert demo data when the database is empty."""
    connection = get_db_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            phone TEXT NOT NULL,
            password TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS restaurants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_name TEXT NOT NULL,
            cuisine TEXT NOT NULL,
            rating REAL NOT NULL,
            image TEXT NOT NULL
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            restaurant_id INTEGER NOT NULL,
            food_name TEXT NOT NULL,
            description TEXT NOT NULL,
            price REAL NOT NULL,
            image TEXT NOT NULL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants (id)
        )
        """
    )

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total_amount REAL NOT NULL,
            order_status TEXT NOT NULL,
            order_date TEXT NOT NULL,
            FOREIGN KEY (user_id) REFERENCES users (id)
        )
        """
    )

    cursor.execute("SELECT COUNT(*) FROM restaurants")
    if cursor.fetchone()[0] == 0:
        restaurants = [
            ("Spice Villa", "Indian", 4.7, "restaurant1.jpg"),
            ("Urban Bites", "Fast Food", 4.5, "restaurant2.jpg"),
            ("Pasta Palace", "Italian", 4.6, "restaurant3.jpg"),
        ]
        cursor.executemany(
            "INSERT INTO restaurants (restaurant_name, cuisine, rating, image) VALUES (?, ?, ?, ?)",
            restaurants,
        )

        menu_items = [
            (1, "Paneer Butter Masala", "Creamy paneer curry served with rich spices.", 220, "food1.jpg"),
            (1, "Veg Biryani", "Aromatic rice cooked with vegetables and masala.", 180, "food2.jpg"),
            (1, "Butter Naan", "Soft Indian bread topped with butter.", 45, "food3.jpg"),
            (2, "Cheese Burger", "Fresh bun, crispy patty, cheese, and sauces.", 150, "food4.jpg"),
            (2, "French Fries", "Crispy golden potato fries.", 90, "food5.jpg"),
            (2, "Cold Coffee", "Chilled coffee with creamy foam.", 120, "food6.jpg"),
            (3, "White Sauce Pasta", "Pasta tossed in creamy white sauce.", 240, "food7.jpg"),
            (3, "Margherita Pizza", "Classic cheese pizza with tomato sauce.", 280, "food8.jpg"),
            (3, "Garlic Bread", "Toasted bread with garlic butter.", 110, "food9.jpg"),
        ]
        cursor.executemany(
            """
            INSERT INTO menu_items (restaurant_id, food_name, description, price, image)
            VALUES (?, ?, ?, ?, ?)
            """,
            menu_items,
        )

    cursor.execute("SELECT COUNT(*) FROM users WHERE email = ?", ("admin@dinedash.com",))
    if cursor.fetchone()[0] == 0:
        cursor.execute(
            "INSERT INTO users (name, email, phone, password) VALUES (?, ?, ?, ?)",
            ("Admin", "admin@dinedash.com", "9999999999", "admin123"),
        )

    connection.commit()
    connection.close()


@app.context_processor
def inject_cart_count():
    cart = session.get("cart", {})
    return {"cart_count": sum(cart.values())}


@app.route("/")
def index():
    connection = get_db_connection()
    restaurants = connection.execute("SELECT * FROM restaurants LIMIT 3").fetchall()
    popular_items = connection.execute("SELECT * FROM menu_items LIMIT 4").fetchall()
    connection.close()
    return render_template("index.html", restaurants=restaurants, popular_items=popular_items)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]
        confirm_password = request.form["confirm_password"]

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return redirect(url_for("register"))

        connection = get_db_connection()
        try:
            connection.execute(
                "INSERT INTO users (name, email, phone, password) VALUES (?, ?, ?, ?)",
                (name, email, phone, password),
            )
            connection.commit()
            flash("Registration successful. Please login.", "success")
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            flash("Email already registered.", "danger")
        finally:
            connection.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        connection = get_db_connection()
        user = connection.execute(
            "SELECT * FROM users WHERE email = ? AND password = ?", (email, password)
        ).fetchone()
        connection.close()

        if user:
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["is_admin"] = user["email"] == "admin@dinedash.com"
            flash("Login successful.", "success")
            return redirect(url_for("index"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/restaurants")
def restaurants():
    search = request.args.get("search", "")
    connection = get_db_connection()
    if search:
        rows = connection.execute(
            "SELECT * FROM restaurants WHERE restaurant_name LIKE ? OR cuisine LIKE ?",
            (f"%{search}%", f"%{search}%"),
        ).fetchall()
    else:
        rows = connection.execute("SELECT * FROM restaurants").fetchall()
    connection.close()
    return render_template("restaurants.html", restaurants=rows, search=search)


@app.route("/restaurant/<int:id>")
def restaurant_details(id):
    connection = get_db_connection()
    restaurant = connection.execute("SELECT * FROM restaurants WHERE id = ?", (id,)).fetchone()
    menu_items = connection.execute("SELECT * FROM menu_items WHERE restaurant_id = ?", (id,)).fetchall()
    connection.close()

    if restaurant is None:
        flash("Restaurant not found.", "danger")
        return redirect(url_for("restaurants"))

    return render_template("restaurant_details.html", restaurant=restaurant, menu_items=menu_items)


@app.route("/add_to_cart/<int:item_id>")
def add_to_cart(item_id):
    cart = session.get("cart", {})
    item_key = str(item_id)
    cart[item_key] = cart.get(item_key, 0) + 1
    session["cart"] = cart
    flash("Item added to cart.", "success")
    return redirect(request.referrer or url_for("restaurants"))


@app.route("/cart")
def cart():
    cart_items, total = get_cart_details()
    return render_template("cart.html", cart_items=cart_items, total=total)


@app.route("/update_cart/<int:item_id>/<action>")
def update_cart(item_id, action):
    cart = session.get("cart", {})
    item_key = str(item_id)

    if item_key in cart:
        if action == "increase":
            cart[item_key] += 1
        elif action == "decrease":
            cart[item_key] -= 1
            if cart[item_key] <= 0:
                cart.pop(item_key)
        elif action == "remove":
            cart.pop(item_key)

    session["cart"] = cart
    return redirect(url_for("cart"))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if "user_id" not in session:
        flash("Please login before checkout.", "warning")
        return redirect(url_for("login"))

    cart_items, total = get_cart_details()
    if not cart_items:
        flash("Your cart is empty.", "warning")
        return redirect(url_for("cart"))

    if request.method == "POST":
        connection = get_db_connection()
        cursor = connection.execute(
            """
            INSERT INTO orders (user_id, total_amount, order_status, order_date)
            VALUES (?, ?, ?, ?)
            """,
            (session["user_id"], total, "Order Placed", datetime.now().strftime("%d-%m-%Y %I:%M %p")),
        )
        connection.commit()
        order_id = cursor.lastrowid
        connection.close()
        session["cart"] = {}
        flash("Order placed successfully.", "success")
        return redirect(url_for("tracking", order_id=order_id))

    return render_template("checkout.html", cart_items=cart_items, total=total)


@app.route("/tracking")
def tracking():
    order_id = request.args.get("order_id")
    connection = get_db_connection()
    if order_id:
        order = connection.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    elif "user_id" in session:
        order = connection.execute(
            "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC LIMIT 1", (session["user_id"],)
        ).fetchone()
    else:
        order = None
    connection.close()
    return render_template("tracking.html", order=order)


@app.route("/profile")
def profile():
    if "user_id" not in session:
        flash("Please login to view your profile.", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()
    user = connection.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()
    orders = connection.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY id DESC", (session["user_id"],)
    ).fetchall()
    connection.close()
    return render_template("profile.html", user=user, orders=orders)


@app.route("/admin")
def admin():
    if not session.get("is_admin"):
        flash("Admin access required. Login with admin@dinedash.com / admin123", "warning")
        return redirect(url_for("login"))

    connection = get_db_connection()
    users_count = connection.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    restaurants_count = connection.execute("SELECT COUNT(*) FROM restaurants").fetchone()[0]
    orders_count = connection.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    revenue = connection.execute("SELECT COALESCE(SUM(total_amount), 0) FROM orders").fetchone()[0]
    orders = connection.execute(
        """
        SELECT orders.*, users.name
        FROM orders
        JOIN users ON users.id = orders.user_id
        ORDER BY orders.id DESC
        """
    ).fetchall()
    connection.close()

    return render_template(
        "admin_dashboard.html",
        users_count=users_count,
        restaurants_count=restaurants_count,
        orders_count=orders_count,
        revenue=revenue,
        orders=orders,
    )


def get_cart_details():
    """Return selected cart items with quantity and total amount."""
    cart = session.get("cart", {})
    cart_items = []
    total = 0

    if not cart:
        return cart_items, total

    connection = get_db_connection()
    for item_id, quantity in cart.items():
        item = connection.execute("SELECT * FROM menu_items WHERE id = ?", (item_id,)).fetchone()
        if item:
            subtotal = item["price"] * quantity
            total += subtotal
            cart_items.append({"item": item, "quantity": quantity, "subtotal": subtotal})
    connection.close()
    return cart_items, total


if __name__ == "__main__":
    init_db()
    app.run(debug=True)
