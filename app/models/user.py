from flask_login import UserMixin


class User(UserMixin):
    def __init__(self, user_id, email, display_name, password_hash=None):
        self.id = str(user_id)
        self.email = email
        self.display_name = display_name
        self.password_hash = password_hash
