from flask import Flask, request, jsonify
from bakong_khqr import KHQR
from flask_cors import CORS
from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()

app = Flask(__name__)
CORS(app, resources={
    r"/api/*": {
        "origins": "*",
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    }
})

# Initialize KHQR with your token from environment
khqr = KHQR(os.getenv('BAKONG_KEY'))

@app.route('/api/create-qr', methods=['POST'])
def create_qr():
    try:
        data = request.json
        qr_string = khqr.create_qr(
            bank_account=data.get('bank_account'),
            merchant_name=data.get('merchant_name'),
            merchant_city=data.get('merchant_city'),
            amount=float(data.get('amount')),
            currency=data.get('currency', 'KHR'),
            store_label=data.get('store_label'),
            phone_number=data.get('phone_number'),
            bill_number=data.get('bill_number'),
            terminal_label=data.get('terminal_label'),
            static=data.get('static', False)
        )
        return jsonify({'qr_string': qr_string}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/generate-md5', methods=['POST'])
def generate_md5():
    try:
        data = request.json
        qr_string = data.get('qr_string')
        md5 = khqr.generate_md5(qr_string)
        return jsonify({'md5': md5}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/check-payment', methods=['POST'])
def check_payment():
    try:
        data = request.json
        result = khqr.check_payment(md5=data.get('md5'))
        return jsonify({'status': result}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

@app.route('/api/qr-image', methods=['POST'])
def qr_image():
    try:
        data = request.json
        image_path = khqr.qr_image(
            qr=data.get('qr'),
            output_path=data.get('output_path', 'khqr_image.png'),
            format=data.get('format', 'png')
        )
        return jsonify({'image_path': image_path}), 200
    except Exception as e:
        return jsonify({'error': str(e)}), 400

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=8080)