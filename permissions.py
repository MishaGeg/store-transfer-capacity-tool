from functools import wraps

from flask import abort
from flask_login import current_user, login_required

MANAGEMENT_ROLES = ("admin", "supply_chain")


def roles_required(*roles):
    def decorator(route_function):
        @wraps(route_function)
        @login_required
        def protected_route(*args, **kwargs):
            if current_user.role not in roles:
                abort(403)

            return route_function(*args, **kwargs)

        return protected_route

    return decorator


supply_chain_required = roles_required(*MANAGEMENT_ROLES)
admin_required = roles_required("admin")
