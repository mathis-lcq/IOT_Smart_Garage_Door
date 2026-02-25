from flask import Blueprint, request, jsonify, current_app
from datetime import datetime
from bson import ObjectId
import hashlib
from functools import wraps

# Create blueprint for garage-specific APIs
garage_api = Blueprint('garage_api', __name__, url_prefix='/api/garage')


# Authentication decorator
def require_auth(f):
    """Decorator to require JWT authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing or invalid authorization header'}), 401
        
        token = auth_header.split(' ')[1]
        auth_service = current_app.config['AUTH_SERVICE']
        payload = auth_service.verify_token(token)
        
        if not payload:
            return jsonify({'error': 'Invalid or expired token'}), 401
        
        # Add user info to request context
        request.user_id = payload['user_id']
        request.username = payload['username']
        request.user_garages = payload['garages']
        
        return f(*args, **kwargs)
    
    return decorated_function


def require_garage_access(f):
    """Decorator to check if user has access to specific garage"""
    @wraps(f)
    def decorated_function(garage_id, *args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header or not auth_header.startswith('Bearer '):
            return jsonify({'error': 'Missing or invalid authorization header'}), 401
        
        token = auth_header.split(' ')[1]
        auth_service = current_app.config['AUTH_SERVICE']
        payload = auth_service.verify_token(token)
        
        if not payload:
            return jsonify({'error': 'Invalid or expired token'}), 401
        
        garages = payload.get('garages', [])
        if garages and garage_id not in garages:
            return jsonify({'error': 'Access denied to this garage'}), 403
        
        request.user_id = payload['user_id']
        request.username = payload['username']
        request.user_garages = payload['garages']
        
        return f(garage_id, *args, **kwargs)
    
    return decorated_function


# Authentication endpoints
@garage_api.route('/auth/register', methods=['POST'])
def register_user():
    """Register a new user"""
    try:
        data = request.get_json()
        username = data.get('username')
        pin = data.get('pin')
        garages = data.get('garages', [])
        
        if not username or not pin:
            return jsonify({'error': 'Username and PIN are required'}), 400
        
        auth_service = current_app.config['AUTH_SERVICE']
        user = auth_service.create_user(username, pin, garages)
        
        if not user:
            return jsonify({'error': 'Failed to create user (may already exist)'}), 400
        
        return jsonify({
            'message': 'User registered successfully',
            'user_id': user['_id'],
            'username': username
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/auth/login', methods=['POST'])
def login_user():
    """Login and get JWT token"""
    try:
        data = request.get_json()
        username = data.get('username')
        pin = data.get('pin')
        
        if not username or not pin:
            return jsonify({'error': 'Username and PIN are required'}), 400
        
        auth_service = current_app.config['AUTH_SERVICE']
        user = auth_service.authenticate_user(username, pin)
        
        if not user:
            return jsonify({'error': 'Invalid credentials'}), 401
        
        # Generate JWT token
        token = auth_service.generate_token(
            user_id=str(user['_id']),
            username=user['username'],
            garages=user['garages']
        )
        
        return jsonify({
            'token': token,
            'user_id': str(user['_id']),
            'username': user['username'],
            'garages': user['garages']
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/auth/login-pin', methods=['POST'])
def login_user_with_pin():
    """Login with PIN only and get JWT token"""
    try:
        data = request.get_json() or {}
        pin = data.get('pin')

        if not pin:
            return jsonify({'error': 'PIN is required'}), 400

        auth_service = current_app.config['AUTH_SERVICE']
        user, ambiguous_usernames = auth_service.authenticate_user_by_pin(pin)

        if user is None:
            if ambiguous_usernames:
                return jsonify({
                    'error': 'PIN matches multiple users. Please login with username and PIN.',
                    'requires_username': True,
                    'usernames': ambiguous_usernames,
                }), 409
            return jsonify({'error': 'Invalid credentials'}), 401

        token = auth_service.generate_token(
            user_id=str(user['_id']),
            username=user['username'],
            garages=user['garages']
        )

        return jsonify({
            'token': token,
            'user_id': str(user['_id']),
            'username': user['username'],
            'garages': user['garages']
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/auth/refresh', methods=['POST'])
@require_auth
def refresh_token():
    """Refresh JWT token"""
    try:
        auth_header = request.headers.get('Authorization')
        token = auth_header.split(' ')[1]
        
        auth_service = current_app.config['AUTH_SERVICE']
        new_token = auth_service.refresh_token(token)
        
        if not new_token:
            return jsonify({'error': 'Failed to refresh token'}), 400
        
        return jsonify({'token': new_token}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/auth/grant-garage', methods=['POST'])
@require_auth
def grant_garage_access():
    """Grant an existing garage access to a user"""
    try:
        data = request.get_json() or {}
        username = data.get('username')
        garage_id = data.get('garage_id')

        if not username or not garage_id:
            return jsonify({'error': 'username and garage_id are required'}), 400

        # Allow admin to grant any garage. Non-admin can grant only garages they already access.
        if request.username != 'admin':
            requester_garages = request.user_garages or []
            if requester_garages and garage_id not in requester_garages:
                return jsonify({'error': 'Access denied to this garage'}), 403

        # Ensure garage exists
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404

        auth_service = current_app.config['AUTH_SERVICE']
        success = auth_service.add_garage_to_user(username, garage_id)

        if not success:
            return jsonify({'error': 'Failed to grant garage access (user may not exist)'}), 400

        return jsonify({
            'message': 'Garage access granted',
            'username': username,
            'garage_id': garage_id,
        }), 200

    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/create', methods=['POST'])
@require_auth
def create_garage():
    """Create a new Smart Garage Digital Replica and Digital Twin"""
    try:
        data = request.get_json()
        required_fields = ['name', 'location']
        if not all(field in data for field in required_fields):
            return jsonify({'error': 'Missing required fields: name, location'}), 400

        # Get services from app config
        db_service = current_app.config['DB_SERVICE']
        dt_factory = current_app.config['DT_FACTORY']
        
        # Use authenticated user as owner
        owner_id = request.user_id
        
        # Prepare garage data
        garage_id = str(ObjectId())
        garage_data = {
            '_id': garage_id,
            'type': 'smart_garages',
            'profile': {
                'name': data['name'],
                'description': data.get('description', f"Smart Garage: {data['name']}"),
                'location': data['location'],
                'garage_type': data.get('garage_type', 'residential'),
                'installation_date': datetime.utcnow(),
                'hardware_version': data.get('hardware_version', 'v1.0'),
                'firmware_version': data.get('firmware_version', '1.0.0'),
            },
            'metadata': {
                'owner_id': owner_id,
                'device_id': data.get('device_id'),  # MAC address from Arduino
                'created_at': datetime.utcnow(),
                'updated_at': datetime.utcnow(),
                'last_command_at': None,
                'status': 'active',
            },
            'data': {
                'door_status': 'closed',
                'last_opened_at': None,
                'last_closed_at': None,
                'activity_logs': [],
                'authorized_pins': [],
                'geofence_enabled': data.get('geofence_enabled', False),
                'auto_close_enabled': data.get('auto_close_enabled', True),
                'auto_close_delay': data.get('auto_close_delay', 300),
            }
        }
        
        # Save the Digital Replica directly (validation happens in DatabaseService)
        dr_id = db_service.save_dr('smart_garages', garage_data)
        
        # Create Digital Twin
        dt_id = dt_factory.create_dt(
            name=f"DT_{data['name']}_{garage_id}",
            description=f"Digital Twin for {data['name']}"
        )
        
        # Link DR to DT
        dt_factory.add_digital_replica(dt_id, 'smart_garages', dr_id)
        
        # Grant access to user
        auth_service = current_app.config['AUTH_SERVICE']
        auth_service.add_garage_to_user(request.username, dr_id)
        
        return jsonify({
            'dr_id': dr_id,
            'dt_id': dt_id,
            'message': 'Smart Garage created successfully'
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>', methods=['GET'])
@require_garage_access
def get_garage(garage_id):
    """Get Smart Garage details"""
    try:
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Convert datetime objects to ISO format
        def convert_datetime(obj):
            if isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            elif isinstance(obj, datetime):
                return obj.isoformat() + 'Z'
            return obj
        
        garage = convert_datetime(garage)
        return jsonify(garage), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/status', methods=['GET'])
@require_garage_access
def get_garage_status(garage_id):
    """Get current garage door status"""
    try:
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        return jsonify({
            'door_status': garage['data']['door_status'],
            'last_updated': garage['metadata']['updated_at'].isoformat() + 'Z' if garage['metadata']['updated_at'] else None
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/command', methods=['POST'])
@require_garage_access
def send_command(garage_id):
    """Send command to garage (open, close, stop)"""
    try:
        data = request.get_json()
        command = data.get('command')
        
        if not command:
            return jsonify({'error': 'Command is required'}), 400
        
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Get services
        db_service = current_app.config['DB_SERVICE']
        mqtt_service = current_app.config['MQTT_SERVICE']
        notification_service = current_app.config['NOTIFICATION_SERVICE']
        
        # Publish command to MQTT broker (Arduino will receive it)
        extra_data = {
            key: value
            for key, value in (data or {}).items()
            if key not in ['command', 'user_id']
        }
        mqtt_success = mqtt_service.publish_command(
            garage_id=garage_id,
            command=command,
            user_id=request.user_id,
            **extra_data
        )
        
        if not mqtt_success:
            return jsonify({'error': 'Failed to publish command to MQTT broker'}), 500
        
        # Process command and update database
        update_data = {
            'metadata.last_command_at': datetime.utcnow(),
            'metadata.updated_at': datetime.utcnow()
        }
        
        activity_log = {
            'timestamp': datetime.utcnow(),
            'event_type': command,
            'details': f'Command {command} sent by {request.username}',
            'user_id': request.user_id
        }
        
        # Don't update door status here - let Arduino publish actual status via MQTT
        if command in ['open_door', 'open']:
            activity_log['event_type'] = 'command_sent'
            activity_log['details'] = 'Open door command sent'
            
        elif command in ['close_door', 'close']:
            activity_log['event_type'] = 'command_sent'
            activity_log['details'] = 'Close door command sent'
            
        elif command == 'stop_door':
            activity_log['event_type'] = 'command_sent'
            activity_log['details'] = 'Stop door command sent'
            
        else:
            return jsonify({'error': f'Unknown command: {command}'}), 400
        
        # Update database
        db_service.update_dr('smart_garages', garage_id, update_data)
        
        # Add activity log
        garage = db_service.get_dr('smart_garages', garage_id)
        garage['data']['activity_logs'].append(activity_log)
        db_service.update_dr('smart_garages', garage_id, {
            'data.activity_logs': garage['data']['activity_logs']
        })
        
        # Send notification
        notification_service.send_info(
            garage_id=garage_id,
            title=f"Command: {command}",
            message=f"Command sent by {request.username}",
            user_id=request.user_id
        )
        
        return jsonify({
            'message': f'Command {command} sent successfully',
            'mqtt_published': mqtt_success
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@garage_api.route('/<garage_id>/pins', methods=['GET'])
@require_garage_access
def get_pins(garage_id):
    """Get list of authorized PINs with usernames"""
    try:
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Check if authorized_pins is list of strings (old format) or list of dicts (new format)
        pins_data = garage['data'].get('authorized_pins', [])
        if pins_data and isinstance(pins_data[0], str):
            # Old format - just hashes
            formatted_pins = [{'pin_hash': p, 'username': 'unknown'} for p in pins_data]
        else:
            # New format - objects with pin_hash and username
            formatted_pins = pins_data
        
        return jsonify({
            'pins': formatted_pins
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/pins', methods=['POST'])
@require_garage_access
def add_pin(garage_id):
    """Add a new authorized PIN and create user"""
    try:
        data = request.get_json()
        pin = data.get('pin')
        user_name = data.get('user_name')
        
        if not pin or not user_name:
            return jsonify({'error': 'PIN and user_name are required'}), 400
        
        # Hash the PIN
        pin_hash = hashlib.sha256(pin.encode()).hexdigest()
        
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Get current pins
        authorized_pins = garage['data'].get('authorized_pins', [])
        
        # Convert old format to new format if needed
        if authorized_pins and isinstance(authorized_pins[0], str):
            authorized_pins = [{'pin_hash': p, 'username': 'unknown'} for p in authorized_pins]
        
        # Check if PIN already exists
        existing_hashes = [p['pin_hash'] for p in authorized_pins]
        if pin_hash in existing_hashes:
            return jsonify({'message': 'PIN already exists'}), 200
        
        # Create user in users collection
        auth_service = current_app.config['AUTH_SERVICE']
        user = auth_service.create_user(
            username=user_name,
            pin=pin,
            garages=[garage_id]
        )
        
        if not user:
            # User might already exist, update pin and ensure garage access
            users_collection = current_app.config['DB_SERVICE'].db["users"]
            existing_user = users_collection.find_one({"username": user_name})
            if existing_user:
                users_collection.update_one(
                    {"username": user_name},
                    {
                        "$set": {
                            "pin_hash": pin_hash,
                            "updated_at": datetime.utcnow()
                        },
                        "$addToSet": {"garages": garage_id}
                    }
                )
        
        # Remove previous PIN entries for the same username, then add the new one
        authorized_pins = [
            p for p in authorized_pins
            if not (isinstance(p, dict) and p.get('username') == user_name)
        ]

        # Add new PIN with username
        authorized_pins.append({
            'pin_hash': pin_hash,
            'username': user_name,
            'pin': pin  # Store actual PIN for display
        })
        
        # Log activity
        activity_log = {
            'timestamp': datetime.utcnow(),
            'event_type': 'pin_added',
            'details': f'PIN added for user: {user_name}',
            'user_id': data.get('admin_id', 'admin')
        }
        if 'activity_logs' not in garage['data']:
            garage['data']['activity_logs'] = []
        garage['data']['activity_logs'].append(activity_log)
        
        current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
            'data.authorized_pins': authorized_pins,
            'data.activity_logs': garage['data']['activity_logs'],
            'metadata.updated_at': datetime.utcnow()
        })
        
        return jsonify({
            'message': 'PIN added successfully and user created',
            'pin_hash': pin_hash
        }), 201
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/pins/<pin_hash>', methods=['DELETE'])
@require_garage_access
def remove_pin(garage_id, pin_hash):
    """Remove an authorized PIN and update user access"""
    try:
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        authorized_pins = garage['data']['authorized_pins']
        pin_found = False
        username = None
        
        # Support both old format (list of strings) and new format (list of objects)
        for i, pin_entry in enumerate(authorized_pins):
            if isinstance(pin_entry, dict):
                # New format: {'pin_hash': '...', 'username': '...', 'pin': '...'}
                if pin_entry.get('pin_hash') == pin_hash:
                    username = pin_entry.get('username', 'unknown')
                    authorized_pins.pop(i)
                    pin_found = True
                    break
            else:
                # Old format: just the hash string
                if pin_entry == pin_hash:
                    authorized_pins.pop(i)
                    pin_found = True
                    break
        
        if pin_found:
            # Remove garage from user's access list if username is known
            if username and username != 'unknown':
                try:
                    users_collection = current_app.config['DB_SERVICE'].db["users"]
                    users_collection.update_one(
                        {"username": username},
                        {"$pull": {"garages": garage_id}}
                    )
                except Exception as e:
                    # Log but don't fail if user update fails
                    pass
            
            # Log activity
            details = f'PIN removed for user: {username}' if username else f'PIN removed: {pin_hash[:8]}...'
            activity_log = {
                'timestamp': datetime.utcnow(),
                'event_type': 'pin_removed',
                'details': details,
                'user_id': request.args.get('admin_id', 'admin')
            }
            garage['data']['activity_logs'].append(activity_log)
            
            current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
                'data.authorized_pins': authorized_pins,
                'data.activity_logs': garage['data']['activity_logs'],
                'metadata.updated_at': datetime.utcnow()
            })
            
            return jsonify({'message': 'PIN removed successfully'}), 200
        else:
            return jsonify({'error': 'PIN not found'}), 404
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/activity-logs', methods=['GET'])
@require_garage_access
def get_activity_logs(garage_id):
    """Get activity logs with optional filtering"""
    try:
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        logs = garage['data']['activity_logs']
        
        # Optional filtering
        limit = request.args.get('limit', type=int)
        event_type = request.args.get('event_type')
        
        if event_type:
            logs = [log for log in logs if log.get('event_type') == event_type]
        
        # Sort by timestamp (most recent first)
        logs = sorted(logs, key=lambda x: x.get('timestamp', datetime.min), reverse=True)
        
        if limit:
            logs = logs[:limit]
        
        # Convert datetime to ISO format
        def convert_datetime(obj):
            if isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            elif isinstance(obj, datetime):
                return obj.isoformat() + 'Z'
            return obj
        
        logs = convert_datetime(logs)
        
        return jsonify({'activity_logs': logs}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/users', methods=['GET'])
@require_garage_access
def get_garage_users(garage_id):
    """Get all users with access to this garage"""
    try:
        # Query users collection for users that have this garage in their garages array
        users_collection = current_app.config['DB_SERVICE'].db["users"]
        users = list(users_collection.find(
            {"garages": garage_id},
            {"_id": 1, "username": 1, "created_at": 1, "last_login": 1}
        ))

        # Remove duplicates defensively (legacy duplicate rows can exist)
        unique_users = []
        seen_ids = set()
        seen_usernames = set()

        for user in users:
            user_id = str(user.get('_id', ''))
            username = (user.get('username') or '').strip().lower()

            if user_id and user_id in seen_ids:
                continue
            if username and username in seen_usernames:
                continue

            if user_id:
                seen_ids.add(user_id)
            if username:
                seen_usernames.add(username)

            unique_users.append(user)

        users = unique_users
        
        # Convert ObjectId and datetime to strings
        for user in users:
            user['_id'] = str(user['_id'])
            if user.get('created_at'):
                user['created_at'] = user['created_at'].isoformat() + 'Z'
            if user.get('last_login'):
                user['last_login'] = user['last_login'].isoformat() + 'Z'
        
        return jsonify({'users': users}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/users/<user_id>', methods=['DELETE'])
@require_garage_access
def remove_garage_user(garage_id, user_id):
    """Remove a user's access to a garage"""
    try:
        from bson.objectid import ObjectId
        from bson.errors import InvalidId
        
        # Get user from users collection
        users_collection = current_app.config['DB_SERVICE'].db["users"]
        try:
            object_id = ObjectId(user_id)
        except InvalidId:
            return jsonify({'error': 'Invalid user ID'}), 400

        user = users_collection.find_one({"_id": object_id})
        
        if not user:
            return jsonify({'error': 'User not found'}), 404
        
        username = user.get('username')
        if not username:
            return jsonify({'error': 'User has no username'}), 400
        
        # Get garage to find and remove the PIN
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Find and remove the PIN entry for this user
        authorized_pins = garage.get('data', {}).get('authorized_pins', [])
        filtered_pins = []
        pin_hash = user.get('pin_hash')

        for pin_entry in authorized_pins:
            # New format: {'pin_hash': '...', 'username': '...', ...}
            if isinstance(pin_entry, dict):
                if pin_entry.get('username') == username:
                    continue
                if pin_hash and pin_entry.get('pin_hash') == pin_hash:
                    continue
                filtered_pins.append(pin_entry)
                continue

            # Old format: raw hash string
            if pin_hash and pin_entry == pin_hash:
                continue
            filtered_pins.append(pin_entry)
        
        # Remove garage from user's access list
        users_collection.update_one(
            {"_id": object_id},
            {"$pull": {"garages": garage_id}}
        )

        # If user has no remaining garage access, remove user from DB
        updated_user = users_collection.find_one({"_id": object_id}, {"garages": 1})
        user_deleted = False
        if updated_user and not updated_user.get("garages"):
            users_collection.delete_one({"_id": object_id})
            user_deleted = True
        
        # Log activity
        activity_log = {
            'timestamp': datetime.utcnow(),
            'event_type': 'user_removed',
            'details': f'User removed: {username}',
            'user_id': request.args.get('admin_id', 'admin')
        }
        garage['data']['activity_logs'].append(activity_log)
        
        # Update garage
        current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
            'data.authorized_pins': filtered_pins,
            'data.activity_logs': garage['data']['activity_logs'],
            'metadata.updated_at': datetime.utcnow()
        })
        
        return jsonify({
            'message': 'User removed successfully',
            'user_deleted': user_deleted
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/owner/<owner_id>', methods=['GET'])
@require_auth
def get_garages_by_owner(owner_id):
    """Get all garages for a specific owner"""
    try:
        garages = current_app.config['DB_SERVICE'].query_drs(
            'smart_garages',
            {'metadata.owner_id': owner_id}
        )
        
        # Convert datetime objects
        def convert_datetime(obj):
            if isinstance(obj, dict):
                return {k: convert_datetime(v) for k, v in obj.items()}
            elif isinstance(obj, list):
                return [convert_datetime(item) for item in obj]
            elif isinstance(obj, datetime):
                return obj.isoformat() + 'Z'
            return obj
        
        garages = convert_datetime(garages)
        
        return jsonify({'garages': garages}), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/device', methods=['PUT'])
@require_garage_access
def link_device(garage_id):
    """Link or update device_id (Arduino MAC address) to a garage"""
    try:
        data = request.get_json()
        device_id = data.get('device_id')
        
        if not device_id:
            return jsonify({'error': 'device_id is required'}), 400
        
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Check if device_id is already linked to another garage
        existing_garages = current_app.config['DB_SERVICE'].query_drs('smart_garages')
        for g in existing_garages:
            if g.get('_id') != garage_id and g.get('metadata', {}).get('device_id') == device_id:
                return jsonify({
                    'error': f'Device {device_id} is already linked to garage {g.get("_id")}'
                }), 409
        
        # Update device_id
        current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
            'metadata.device_id': device_id,
            'metadata.updated_at': datetime.utcnow()
        })
        
        # Log activity
        activity_log = {
            'timestamp': datetime.utcnow(),
            'event_type': 'device_linked',
            'details': f'Device {device_id} linked to garage',
            'user_id': request.user_id
        }
        garage_logs = garage.get('data', {}).get('activity_logs', [])
        garage_logs.append(activity_log)
        current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
            'data.activity_logs': garage_logs
        })
        
        return jsonify({
            'message': 'Device linked successfully',
            'device_id': device_id
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500


@garage_api.route('/<garage_id>/geofence', methods=['PUT'])
@require_garage_access
def toggle_geofence(garage_id):
    """Toggle geofence enabled/disabled for a garage"""
    try:
        data = request.get_json()
        enabled = data.get('enabled')
        
        if not isinstance(enabled, bool):
            return jsonify({'error': 'enabled must be a boolean'}), 400
        
        garage = current_app.config['DB_SERVICE'].get_dr('smart_garages', garage_id)
        if not garage:
            return jsonify({'error': 'Garage not found'}), 404
        
        # Update geofence setting
        current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
            'data.geofence_enabled': enabled,
            'metadata.updated_at': datetime.utcnow()
        })
        
        # Log activity
        activity_log = {
            'timestamp': datetime.utcnow(),
            'event_type': 'geofence_toggled',
            'details': f'Geofence {"enabled" if enabled else "disabled"}',
            'user_id': request.user_id
        }
        garage_logs = garage.get('data', {}).get('activity_logs', [])
        garage_logs.append(activity_log)
        current_app.config['DB_SERVICE'].update_dr('smart_garages', garage_id, {
            'data.activity_logs': garage_logs
        })
        
        return jsonify({
            'message': f'Geofence {"enabled" if enabled else "disabled"} successfully',
            'geofence_enabled': enabled
        }), 200
        
    except Exception as e:
        return jsonify({'error': str(e)}), 500
