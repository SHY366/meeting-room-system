from functools import wraps
from flask import redirect, url_for,g

#装饰器
def login_required(func):
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if not g.user:
            return redirect(url_for('login'))#避免代码冗余，简洁
        return func(*args, **kwargs)
    return decorated_function

def admin_required(func):
    @wraps(func)
    def decorated_function(*args, **kwargs):
        if not g.user:
            return redirect(url_for('login'))
        if g.user.role != 'ADMIN':
            return redirect('/')
        return func(*args, **kwargs)
    return decorated_function


