from flask import Blueprint, current_app, jsonify, render_template, request
from sqlalchemy.exc import SQLAlchemyError

from catalog import BRAND_SEGMENTS, is_valid_pair
from models import BrandCapacity, StockSnapshot, Store, db
from permissions import supply_chain_required

capacities_bp = Blueprint("capacities", __name__)


def capacity_list():
    values = {}
    for row in BrandCapacity.query.all():
        values[(row.store_id, row.brand, row.segment)] = row.capacity

    stocked_pairs = {
        tuple(row)
        for row in db.session.query(StockSnapshot.store_id, StockSnapshot.brand, StockSnapshot.segment)
        .filter(StockSnapshot.category == "FOOTWEAR", StockSnapshot.quantity > 0)
        .all()
    }

    stores = Store.query.filter(Store.type == "store").order_by(Store.name).all()
    result = []

    for store in stores:
        capacities = []
        for brand, segment in BRAND_SEGMENTS:
            if (store.id, brand, segment) not in stocked_pairs:
                continue
            capacities.append(
                {
                    "brand": brand,
                    "segment": segment,
                    "capacity": values.get((store.id, brand, segment)),
                }
            )

        result.append(
            {
                "store_id": store.id,
                "store_name": store.name,
                "total_capacity": store.total_capacity,
                "capacities": capacities,
            }
        )

    return result


def read_capacity(data):
    if not isinstance(data, dict):
        return None, ({"error": "JSON body must be an object"}, 400)

    capacity = data.get("capacity")

    if not isinstance(capacity, int) or isinstance(capacity, bool):
        return None, ({"error": "capacity must be an integer"}, 400)
    if capacity < 0:
        return None, ({"error": "capacity cannot be negative"}, 400)
    if capacity > 2_147_483_647:
        return None, ({"error": "capacity cannot exceed 2147483647"}, 400)
    return capacity, None


@capacities_bp.route("/edit-capacities")
@supply_chain_required
def edit_capacities():
    return render_template("edit-capacities.html")


@capacities_bp.route("/capacities", methods=["GET"])
@supply_chain_required
def show_capacities():
    return jsonify(capacity_list())


@capacities_bp.route("/capacities/<int:store_id>/<brand>/<segment>", methods=["PUT"])
@supply_chain_required
def update_capacities(store_id, brand, segment):
    if (
        not 1 <= store_id <= 2_147_483_647
        or not is_valid_pair(brand, segment)
        or db.session.get(Store, store_id) is None
    ):
        return jsonify({"error": "wrong store/brand/segment"}), 404

    new_capacity, error = read_capacity(request.get_json(silent=True))
    if error:
        return error

    row = BrandCapacity.query.filter_by(store_id=store_id, brand=brand, segment=segment).first()
    if row:
        row.capacity = new_capacity
    else:
        row = BrandCapacity(store_id=store_id, brand=brand, segment=segment, capacity=new_capacity)
        db.session.add(row)
    try:
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save capacity")
        db.session.rollback()
        return {"error": "Could not save capacity. Please try again."}, 500
    return jsonify({"brand": row.brand, "segment": row.segment, "capacity": row.capacity})
