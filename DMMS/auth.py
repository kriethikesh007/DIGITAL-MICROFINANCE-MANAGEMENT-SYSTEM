import bcrypt
from database import users


def create_admin():
    """Ensure a default admin account exists. Called once at import time.

    Uses $setOnInsert so ALL fields are written only on first creation.
    Subsequent startups will find the document and perform no writes,
    preserving any password changes made after initial setup.
    """
    password = "admin123"
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

    users.update_one(
        {"username": "admin"},
        {
            "$setOnInsert": {
                "username":      "admin",
                "password_hash": password_hash,
                "role":          "admin",
                "full_name":     "System Administrator",
            },
        },
        upsert=True,
    )


def login(username: str, password: str):
    """Return the user document if credentials are valid, otherwise None."""
    username = username.strip()
    password = password.strip()

    user = users.find_one({"username": username})
    if not user:
        return None

    # Preferred path: bcrypt hash
    if "password_hash" in user:
        try:
            if bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
                return user
        except Exception:
            pass

    # Legacy fallback: plain-text password stored in old documents
    if user.get("password") == password:
        # Opportunistically upgrade to hashed credential
        new_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
        users.update_one(
            {"_id": user["_id"]},
            {"$set": {"password_hash": new_hash}, "$unset": {"password": ""}},
        )
        return user

    return None


def register_user(username: str, password: str, role: str = "user") -> bool:
    """
    Create a new user account with a bcrypt-hashed password.

    Returns True on success, False if the username is already taken.
    Allowed roles are 'user' (default) and 'admin'.
    """
    username = username.strip()
    password = password.strip()

    if not username or not password:
        return False

    if users.count_documents({"username": username}) > 0:
        return False

    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    users.insert_one({
        "username":      username,
        "password_hash": password_hash,
        "role":          role if role in {"admin", "user"} else "user",
    })
    return True


def get_user_role(username: str) -> str | None:
    """Return the role string for the given username, or None if not found."""
    user = users.find_one({"username": username}, {"role": 1})
    return user.get("role") if user else None


# Initialise the default admin account when this module is imported.
create_admin()
