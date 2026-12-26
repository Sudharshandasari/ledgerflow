import os
import psycopg
from dotenv import load_dotenv
import jwt



from flask import Flask, request
import bcrypt

load_dotenv()

secret_key = os.getenv("JWT_SECRET_KEY")
app = Flask(__name__)

def get_connection():
    return psycopg.connect(
        dbname = os.getenv("DB_NAME"),
        user = os.getenv("DB_USER"),
        password = os.getenv("DB_PASSWORD"),
        host = os.getenv("DB_HOST"),
        port = os.getenv("DB_PORT")
    )



@app.route("/")

def hello():
    return "Welcome to Backend Application!"

@app.route("/register", methods=["POST"])

def register():
    data = request.get_json()

    if not data or not data.get("name") or not data.get("email") or not data.get("password"):
        return {"error": "Missing required fields"}, 400


    password_hash = bcrypt.hashpw(data["password"].encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    conn = None

    try:

        conn = get_connection()

        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO users(name, email, password_hash) VALUES (%s, %s, %s)
            Returning id
            """, 
            (data["name"], data["email"], password_hash)
            )

        user_id = cursor.fetchone()[0]



        conn.commit()



        return {
            "message": "User registered successfully!",
            "user" : {
            "id": user_id,
            "name": data["name"],
            "email": data["email"]
            }
        }, 201
    
    except psycopg.errors.UniqueViolation:
        if conn:
            conn.rollback()
        return {
            "error": "Email already exists"
        }, 400

    except Exception as e:
        if conn:
            conn.rollback()

        print("Database Error:", e)

        return {
            "error": "An error occured while registering the user"
        }, 500

    finally:
        if conn:
            conn.close()


@app.route("/login", methods=["POST"])

def login():
    data = request.get_json()

    if not data or not all(k in data for k in ("email", "password")) or not data.get("email") or not data.get("password"):
        return {"error": "Missing required fields"}, 400

    conn = None
   
    try:

        conn = get_connection()

        cursor = conn.cursor()
        cursor.execute("""
            SELECT id, name, email, password_hash FROM users WHERE email = %s
            """, (data["email"],)
            )

        user = cursor.fetchone()

        if not user:
            return {
                "error": "Invalid Credentials"
            }, 401

        if not bcrypt.checkpw(data["password"].encode("utf-8"), user[3].encode("utf-8")):
            return {
                "error": "Invalid Credentials"
            },401


        payload = {
            "id": user[0]
        }
        
        token = jwt.encode(
            payload,
            secret_key,
            algorithm="HS256"
        )
        return {
            "success": "User Logged in Successfully",
            "token": token
        }, 200



    except Exception as e:

        if conn:
            conn.rollback()
        print("Databse Error While Logging In:",e)

        return {
            "error": "An error occured while Logging in the user"
        }, 500


    finally:
        if conn:
            conn.close()

@app.route("/me", methods = ["GET"])
def me():
    conn = None

    try:

        auth_header = request.headers.get("Authorization")

        if not auth_header:
            return {"error": "Missing Authorization Header"}, 401

        parts = auth_header.split()
        if len(parts) != 2 or parts[0] != "Bearer":
            return {"error": "Invalid Authorization Header"}, 401

        token = parts[1]

        

        decoded = jwt.decode(
            token,
            secret_key,
            algorithms=["HS256"]
        
        )
        if not decoded or not decoded.get("id"):
            return {"error": "Invalid Token"}, 401

        user_id = decoded["id"]

        conn = get_connection()
        cursor = conn.cursor()

        cursor.execute("""
            SELECT id, name, email FROM users WHERE id = %s""", (user_id,))
        user = cursor.fetchone()

        if not user:
            return {"error": "User not found"}, 401

        return{
            "user": user[0],
            "name": user[1],
            "email": user[2]
        }, 200


    except jwt.InvalidTokenError:
        return {"error": "Invalid Token"}, 401


    finally:
        if conn:
            conn.close()
    
    

        




if __name__ =='__main__':
    app.run(debug=True)