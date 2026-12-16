from flask import Blueprint, current_app, jsonify, request
from sqlalchemy.exc import SQLAlchemyError

from capacities import read_capacity, total_only_group
from models import BrandCapacity, Store, db
from permissions import admin_required, supply_chain_required

stores_bp = Blueprint("stores", __name__)

@stores_bp.route("/stores", methods = ["GET"])
@supply_chain_required
def show_stores():
    stores = [
        {"id": s.id, "name": s.name, "type": s.type, "location_code": s.location_code}
        for s in Store.query.all()
    ]
    return jsonify(stores)


@stores_bp.route("/stores/<int:store_id>/total-capacity", methods=["PUT"])
@admin_required
def update_total_capacity(store_id):
    store = db.session.get(Store, store_id) if 1 <= store_id <= 2_147_483_647 else None
    if store is None:
        return jsonify({"error": "wrong store id"}), 404

    new_capacity, error = read_capacity(request.get_json(silent=True))
    if error:
        return error

    store.total_capacity = new_capacity
    group = total_only_group(store.id)
    if group is not None:
        BrandCapacity.query.filter_by(store_id=store.id, brand_group=group).one().capacity = new_capacity
    try:
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save total capacity")
        db.session.rollback()
        return {"error": "Could not save total capacity. Please try again."}, 500
    return jsonify({"store_id": store.id, "total_capacity": store.total_capacity})
