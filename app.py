from flask import Flask, request, jsonify, render_template
from bakong_khqr import KHQR
from flask_cors import CORS
from flask_socketio import SocketIO, emit
from dotenv import load_dotenv
import os
import io
import base64
import threading
import time
import qrcode

# Load environment variables
load_dotenv()

app = Flask(__name__)
app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'your-secret-key-here')
CORS(app, resources={
    r"/api/*": {
        "origins": "*",
        "methods": ["GET", "POST", "OPTIONS"],
        "allow_headers": ["Content-Type"]
    }
})

socketio = SocketIO(app, cors_allowed_origins="*")

# Initialize KHQR with your token from environment
khqr = KHQR(os.getenv('BAKONG_KEY'))

# Store active payment monitoring sessions
active_sessions = {}

@app.route('/')
def index():
    return render_template('index.html')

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
        
        # Generate plain QR code image without KHQR branding
        qr = qrcode.QRCode(
            version=1,
            error_correction=qrcode.constants.ERROR_CORRECT_L,
            box_size=10,
            border=4,
        )
        qr.add_data(qr_string)
        qr.make(fit=True)
        
        img = qr.make_image(fill_color="black", back_color="white")
        
        # Convert to bytes
        img_bytes = io.BytesIO()
        img.save(img_bytes, format='PNG')
        img_bytes.seek(0)
        
        # Convert to base64 for display in browser
        img_base64 = base64.b64encode(img_bytes.getvalue()).decode()
        
        # Generate MD5 for payment checking
        md5 = khqr.generate_md5(qr_string)
        
        return jsonify({
            'qr_string': qr_string,
            'qr_image': f'data:image/png;base64,{img_base64}',
            'md5': md5
        }), 200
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

def monitor_payment(md5, session_id):
    """Monitor payment status with exponential backoff"""
    max_duration = 120  # 2 minutes total
    start_time = time.time()
    attempt = 0
    
    # Better intervals: start fast, then slow down significantly
    # This will result in ~20-25 API calls instead of 104
    intervals = [2, 2, 3, 5, 5, 10, 10, 10]  # Then repeat last interval (10s)
    
    while session_id in active_sessions:
        # Check if we've exceeded max duration
        if time.time() - start_time > max_duration:
            break
            
        try:
            result = khqr.check_payment(md5=md5)
            print(f"Payment check result for {md5}: {result}")
            
            # Check if payment is successful
            is_paid = False
            
            if isinstance(result, dict):
                response_code = result.get('responseCode')
                if response_code == '00':
                    is_paid = True
            elif isinstance(result, str):
                if result.strip().upper() == 'PAID':
                    is_paid = True
            
            if is_paid:
                print(f"✅ Payment successful for MD5: {md5}")
                socketio.emit('payment_status', {
                    'status': 'success',
                    'message': 'Payment received successfully!',
                    'data': result
                }, room=session_id)
                
                if session_id in active_sessions:
                    del active_sessions[session_id]
                break
            else:
                elapsed = int(time.time() - start_time)
                print(f"⏳ Payment pending for {md5}: {result}")
                socketio.emit('payment_status', {
                    'status': 'pending',
                    'message': f'Checking payment... {elapsed}s elapsed',
                    'attempt': attempt + 1,
                    'raw_result': str(result)
                }, room=session_id)
                
        except Exception as e:
            print(f"❌ Error in monitor_payment: {str(e)}")
            socketio.emit('payment_status', {
                'status': 'error',
                'message': f'Error checking payment: {str(e)}'
            }, room=session_id)
        
        # Use exponential backoff
        wait_time = intervals[min(attempt, len(intervals) - 1)]
        time.sleep(wait_time)
        attempt += 1
    
    # Timeout
    if session_id in active_sessions:
        print(f"⏱️ Payment monitoring timeout for MD5: {md5}")
        socketio.emit('payment_status', {
            'status': 'timeout',
            'message': 'Payment monitoring timeout'
        }, room=session_id)
        del active_sessions[session_id]

@socketio.on('connect')
def handle_connect():
    print(f'🔌 Client connected: {request.sid}')

@socketio.on('disconnect')
def handle_disconnect():
    print(f'🔌 Client disconnected: {request.sid}')
    # Clean up session if exists
    if request.sid in active_sessions:
        del active_sessions[request.sid]

@socketio.on('start_monitoring')
def handle_start_monitoring(data):
    md5 = data.get('md5')
    session_id = request.sid
    
    if not md5:
        emit('payment_status', {
            'status': 'error',
            'message': 'MD5 hash is required'
        })
        return
    
    print(f"🚀 Starting payment monitoring for MD5: {md5}, Session: {session_id}")
    
    # Store active session
    active_sessions[session_id] = md5
    
    # Start monitoring in background thread
    thread = threading.Thread(target=monitor_payment, args=(md5, session_id))
    thread.daemon = True
    thread.start()
    
    emit('payment_status', {
        'status': 'monitoring',
        'message': 'Started monitoring payment...'
    })

@socketio.on('stop_monitoring')
def handle_stop_monitoring():
    session_id = request.sid
    if session_id in active_sessions:
        print(f"🛑 Stopping payment monitoring for session: {session_id}")
        del active_sessions[session_id]
        emit('payment_status', {
            'status': 'stopped',
            'message': 'Stopped monitoring payment'
        })

if __name__ == '__main__':
    socketio.run(app, debug=True, host='0.0.0.0', port=8080)