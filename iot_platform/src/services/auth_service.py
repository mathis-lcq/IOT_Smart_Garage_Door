"""
Authentication Service for IoT Platform
Handles JWT token generation, validation, and user authentication
"""
import jwt
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Dict, Optional, List, Tuple
import logging

logger = logging.getLogger(__name__)

# Secret key for JWT (in production, load from environment variable)
SECRET_KEY = secrets.token_hex(32)
ALGORITHM = "HS256"
TOKEN_EXPIRY_HOURS = 24


class AuthService:
    """Service for authentication and authorization"""

    def __init__(self, db_service):
        self.db_service = db_service
        self._init_users_collection()

    def _init_users_collection(self):
        """Initialize users collection in MongoDB"""
        try:
            db = self.db_service.db
            if "users" not in db.list_collection_names():
                db.create_collection("users")
                users_collection = db["users"]
                users_collection.create_index("username", unique=True)
                # PINs are not unique across users (multiple users can share a PIN)
                users_collection.create_index("pin_hash", unique=False)
                logger.info("Users collection created")
            else:
                users_collection = db["users"]
                # Ensure pin_hash index is not unique (avoid registration collisions)
                for index in users_collection.list_indexes():
                    if index.get("name") == "pin_hash_1" and index.get("unique"):
                        users_collection.drop_index("pin_hash_1")
                        users_collection.create_index("pin_hash", unique=False)
                        logger.info("Updated pin_hash index to non-unique")
        except Exception as e:
            logger.error(f"Failed to initialize users collection: {e}")

    @staticmethod
    def hash_pin(pin: str) -> str:
        """Hash a PIN code"""
        return hashlib.sha256(pin.encode()).hexdigest()

    def create_user(
        self, username: str, pin: str, garages: Optional[List[str]] = None
    ) -> Optional[Dict]:
        """
        Create a new user
        
        Args:
            username: Username
            pin: 6-digit PIN code
            garages: List of garage IDs user can access
            
        Returns:
            Dict: User data if created successfully
        """
        try:
            # Validate PIN format
            if not pin.isdigit() or len(pin) != 6:
                logger.error("Invalid PIN format")
                return None

            users_collection = self.db_service.db["users"]
            
            # Check if user exists
            if users_collection.find_one({"username": username}):
                logger.error(f"User {username} already exists")
                return None

            pin_hash = self.hash_pin(pin)
            
            user_data = {
                "username": username,
                "pin_hash": pin_hash,
                "garages": garages or [],
                "tokens": [],
                "created_at": datetime.utcnow(),
                "last_login": None,
            }
            
            result = users_collection.insert_one(user_data)
            user_data["_id"] = str(result.inserted_id)
            
            logger.info(f"User created: {username}")
            return user_data
            
        except Exception as e:
            logger.error(f"Error creating user: {e}")
            return None

    def authenticate_user(self, username: str, pin: str) -> Optional[Dict]:
        """
        Authenticate user with username and PIN
        
        Args:
            username: Username
            pin: 6-digit PIN code
            
        Returns:
            Dict: User data if authenticated successfully
        """
        try:
            users_collection = self.db_service.db["users"]
            pin_hash = self.hash_pin(pin)
            
            user = users_collection.find_one({"username": username, "pin_hash": pin_hash})
            
            if user:
                # Update last login
                users_collection.update_one(
                    {"_id": user["_id"]},
                    {"$set": {"last_login": datetime.utcnow()}}
                )
                logger.info(f"User authenticated: {username}")
                return user
            else:
                logger.warning(f"Authentication failed for user: {username}")
                return None
                
        except Exception as e:
            logger.error(f"Error authenticating user: {e}")
            return None

    def authenticate_user_by_pin(
        self, pin: str
    ) -> Tuple[Optional[Dict], Optional[List[str]]]:
        """
        Authenticate user using PIN only.

        Returns:
            (user, None) when exactly one user matches
            (None, []) when no user matches
            (None, [usernames...]) when multiple users match (ambiguous)
        """
        try:
            users_collection = self.db_service.db["users"]
            pin_hash = self.hash_pin(pin)

            users = list(users_collection.find({"pin_hash": pin_hash}))

            if len(users) == 1:
                user = users[0]
                users_collection.update_one(
                    {"_id": user["_id"]},
                    {"$set": {"last_login": datetime.utcnow()}},
                )
                logger.info(f"User authenticated by PIN: {user.get('username')}")
                return user, None

            if len(users) > 1:
                usernames = [u.get("username", "") for u in users if u.get("username")]
                logger.warning(
                    f"PIN-only authentication ambiguous for {len(usernames)} users"
                )
                return None, usernames

            logger.warning("PIN-only authentication failed: no matching user")
            return None, []

        except Exception as e:
            logger.error(f"Error authenticating by PIN: {e}")
            return None, []

    def generate_token(self, user_id: str, username: str, garages: List[str]) -> str:
        """
        Generate JWT token for authenticated user
        
        Args:
            user_id: User ID
            username: Username
            garages: List of garage IDs user can access
            
        Returns:
            str: JWT token
        """
        try:
            payload = {
                "user_id": str(user_id),
                "username": username,
                "garages": garages,
                "exp": datetime.utcnow() + timedelta(hours=TOKEN_EXPIRY_HOURS),
                "iat": datetime.utcnow(),
            }
            
            token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
            
            # Store token ref in user document
            users_collection = self.db_service.db["users"]
            users_collection.update_one(
                {"_id": user_id},
                {
                    "$push": {
                        "tokens": {
                            "token": token[:20] + "...",  # Store prefix only
                            "created_at": datetime.utcnow(),
                        }
                    }
                },
            )
            
            logger.info(f"Token generated for user: {username}")
            return token
            
        except Exception as e:
            logger.error(f"Error generating token: {e}")
            return ""

    def verify_token(self, token: str) -> Optional[Dict]:
        """
        Verify JWT token and return payload
        
        Args:
            token: JWT token string
            
        Returns:
            Dict: Token payload if valid, None otherwise
        """
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            return payload
        except jwt.ExpiredSignatureError:
            logger.warning("Token expired")
            return None
        except jwt.InvalidTokenError:
            logger.warning("Invalid token")
            return None

    def check_garage_access(self, token: str, garage_id: str) -> bool:
        """
        Check if user has access to a specific garage
        
        Args:
            token: JWT token
            garage_id: Garage ID to check access for
            
        Returns:
            bool: True if user has access
        """
        try:
            payload = self.verify_token(token)
            if not payload:
                return False

            # Check if garage in user's authorized garages
            garages = payload.get("garages", [])
            
            # If user has no specific garages, allow access to all (admin)
            if not garages:
                return True
                
            return garage_id in garages
            
        except Exception as e:
            logger.error(f"Error checking garage access: {e}")
            return False

    def add_garage_to_user(self, username: str, garage_id: str) -> bool:
        """
        Add garage access to user
        
        Args:
            username: Username
            garage_id: Garage ID to grant access to
            
        Returns:
            bool: True if added successfully
        """
        try:
            users_collection = self.db_service.db["users"]
            result = users_collection.update_one(
                {"username": username},
                {"$addToSet": {"garages": garage_id}}
            )

            if result.matched_count == 0:
                logger.warning(f"User not found while granting garage access: {username}")
                return False

            if result.modified_count > 0:
                logger.info(f"Added garage {garage_id} to user {username}")
            else:
                logger.info(f"Garage {garage_id} already granted to user {username}")
            return True
            
        except Exception as e:
            logger.error(f"Error adding garage to user: {e}")
            return False

    def refresh_token(self, old_token: str) -> Optional[str]:
        """
        Refresh JWT token
        
        Args:
            old_token: Current JWT token
            
        Returns:
            str: New JWT token if successful
        """
        try:
            payload = self.verify_token(old_token)
            if not payload:
                return None

            # Generate new token with updated expiry
            new_token = self.generate_token(
                user_id=payload["user_id"],
                username=payload["username"],
                garages=payload["garages"],
            )
            
            return new_token
            
        except Exception as e:
            logger.error(f"Error refreshing token: {e}")
            return None
