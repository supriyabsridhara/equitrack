from pymongo.errors import DuplicateKeyError

from app.models.user import User
from app.utils.mongo_utils import to_object_id, utcnow


class DuplicateUserError(ValueError):
    pass


class UserRepository:
    def __init__(self, db):
        self.col = db["users"]
        self.col.create_index("email", unique=True)
        self.col.create_index("google_sub", unique=True, sparse=True)

    def get_by_id(self, user_id):
        oid = to_object_id(user_id)
        doc = self.col.find_one({"_id": oid}) if oid else None
        return self._to_user(doc)

    def get_by_email(self, email):
        return self._to_user(self.col.find_one({"email": email.strip().lower()}))

    def get_by_google_sub(self, google_sub):
        return self._to_user(self.col.find_one({"google_sub": google_sub}))

    def create_password_user(self, email, display_name, password_hash):
        now = utcnow()
        doc = {
            "email": email.strip().lower(),
            "display_name": display_name.strip(),
            "password_hash": password_hash,
            "created_at": now,
            "updated_at": now,
        }
        try:
            result = self.col.insert_one(doc)
        except DuplicateKeyError as exc:
            raise DuplicateUserError("An account already exists for this email.") from exc
        doc["_id"] = result.inserted_id
        return self._to_user(doc)

    def get_or_link_google_user(self, google_sub, email, display_name):
        now = utcnow()
        doc = self.col.find_one({"google_sub": google_sub})
        if doc:
            self.col.update_one({"_id": doc["_id"]}, {"$set": {
                "display_name": display_name,
                "updated_at": now,
            }})
            doc["display_name"] = display_name
            return self._to_user(doc)

        doc = self.col.find_one({"email": email})
        if doc:
            if doc.get("google_sub") and doc["google_sub"] != google_sub:
                raise DuplicateUserError("This email is already linked to another Google account.")
            try:
                self.col.update_one({"_id": doc["_id"]}, {"$set": {
                    "google_sub": google_sub,
                    "display_name": display_name,
                    "updated_at": now,
                }})
            except DuplicateKeyError as exc:
                raise DuplicateUserError(
                    "This email is already linked to another Google account."
                ) from exc
            doc["google_sub"] = google_sub
            doc["display_name"] = display_name
            return self._to_user(doc)

        doc = {
            "email": email,
            "display_name": display_name,
            "google_sub": google_sub,
            "created_at": now,
            "updated_at": now,
        }
        try:
            result = self.col.insert_one(doc)
        except DuplicateKeyError as exc:
            raise DuplicateUserError("An account already exists for this email.") from exc
        doc["_id"] = result.inserted_id
        return self._to_user(doc)

    @staticmethod
    def _to_user(doc):
        if not doc:
            return None
        return User(
            doc["_id"],
            doc["email"],
            doc.get("display_name") or doc["email"],
            doc.get("password_hash"),
        )
