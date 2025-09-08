from flask import Flask, render_template, request, redirect, session, jsonify
import pandas as pd
import numpy as np
import joblib
import os
from flask_pymongo import PyMongo
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv
from urllib.parse import quote_plus
import sys
import io

from flask import Flask, render_template, request, redirect, session
from flask_pymongo import PyMongo
from flask_bcrypt import Bcrypt
from dotenv import load_dotenv
import os
import joblib
import pandas as pd 
import numpy as np
import datetime
from urllib.parse import quote_plus
import sys
import io
from flask import Flask
from dotenv import load_dotenv
import os
import json 

load_dotenv()  # Ensure this is at the top



# Fix Windows console encoding
if sys.stdout.encoding != 'UTF-8':
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='ignore')

app = Flask(__name__)

# Load the model and preprocessing objects
model = joblib.load('car_price_model.pkl')
preprocessor = joblib.load('preprocessor.pkl')

# MongoDB configuration
username = quote_plus(os.getenv('DB_USERNAME', 'your_username'))
password = quote_plus(os.getenv('DB_PASSWORD', 'your_password'))
host = os.getenv('DB_HOST', 'localhost')
port = os.getenv('DB_PORT', '27017')
db_name = os.getenv('DB_NAME', 'your_database')

app.secret_key = os.getenv('SECRET_KEY', 'fallback-key-for-dev') 
app.config['MONGO_URI'] = 'mongodb://localhost:27017/car_prediction_db' 

try:
    mongo = PyMongo(app)
    mongo.db.command('ping')
    print("MongoDB connected successfully!")  # Removed Unicode symbol
except Exception as e:
    print(f"MongoDB connection failed: {str(e)}") 

bcrypt = Bcrypt(app)

# Remove the duplicate '/' route
@app.route('/')
def index():
    return redirect('/login')



@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']

        users = mongo.db.register
        user_data = users.find_one({'username': username})

        if user_data and bcrypt.check_password_hash(user_data['password'], password):
            session['username'] = username
            
            login_sessions = mongo.db.login_sessions
            login_sessions.insert_one({'username': username})
            
            return redirect('/secured')
        else:
            return "Invalid username or password. <a href='/login'>Try again</a>"
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        username = request.form['username']
        password = request.form['password']

        users = mongo.db.register
        existing_user = users.find_one({'username': username})

        if existing_user:
            return "Username already exists. <a href='/register'>Try again</a>"

        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        users.insert_one({'first_name': first_name, 'last_name': last_name, 'username': username, 'password': hashed_password})
        return redirect('/login')
    return render_template('register.html')





@app.route('/contact')
def contact():
    return render_template("contact.html")


@app.route('/predict', methods=['GET', 'POST'])
def predict():
    if 'username' not in session:
        return redirect('/login')
    

    if request.method == 'GET':
        # Get user info for the template
        users = mongo.db.register
        user_data = users.find_one({'username': session['username']})
        
        # Render the form with default values
        return render_template('prediction.html', 
                            first_name=user_data.get('first_name', ''),
                            last_name=user_data.get('last_name', ''))
    
    try:
        # Get data from form
        data = {
            'km_driven': int(request.form['km_driven']),
            'fuel': request.form['fuel'],
            'seller_type': request.form['seller_type'],
            'transmission': request.form['transmission'],
            'owner': int(request.form['owner']),
            'mileage': float(request.form['mileage']),
            'engine': float(request.form['engine']),
            'max_power': float(request.form['max_power']),
            'seats': int(request.form['seats']),
            'car_age': int(request.form['car_age']),
            'brand': request.form['brand']
        }
        
        # Create DataFrame
        input_df = pd.DataFrame([{
            'km_driven': data['km_driven'],
            'fuel': data['fuel'],
            'seller_type': data['seller_type'],
            'transmission': data['transmission'],
            'owner': data['owner'],
            'mileage(km/ltr/kg)': data['mileage'],
            'engine': data['engine'],
            'max_power': data['max_power'],
            'seats': data['seats'],
            'car_age': data['car_age'],
            'brand': data['brand']
        }])
        
        # Add derived features
        input_df['power_to_weight'] = input_df['max_power'] / input_df['engine']
        input_df['km_driven_per_year'] = input_df['km_driven'] / input_df['car_age']
        
        # Predict
        log_price = model.predict(input_df)
        price = np.expm1(log_price)[0]
        
        # Get user info for the template
        users = mongo.db.register
        user_data = users.find_one({'username': session['username']})
        
        return render_template('prediction.html', 
                            prediction_text=f'Predicted Car Price: ₹{price:,.2f}',
                            form_data=data,
                            first_name=user_data.get('first_name', ''),
                            last_name=user_data.get('last_name', ''))
    
    except Exception as e:
        return render_template('prediction.html', 
                            error=f'Error in prediction: {str(e)}',
                            first_name=user_data.get('first_name', ''),
                            last_name=user_data.get('last_name', ''))
        

@app.route('/secured')
def secured():
    if 'username' in session:
        users = mongo.db.register
        user_data = users.find_one({'username': session['username']})

        first_name = user_data.get('first_name', '')
        last_name = user_data.get('last_name', '')

        return render_template('secured_page.html', first_name=first_name, last_name=last_name)
    else:
        return redirect('/login')          
@app.route('/logout')
def logout():
    if 'username' in session:
        login_sessions = mongo.db.login_sessions
        login_sessions.delete_one({'username': session['username']})

    session.pop('username', None)

    return redirect('/login')  

   
if __name__ == '__main__':
    app.run(debug=True)