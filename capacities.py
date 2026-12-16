from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user
from sqlalchemy.exc import SQLAlchemyError

from catalog import CAPACITY_GROUPS, HIDDEN_LOCATION_CODES, capacity_group_pairs
from models import BrandCapacity, StockSnapshot, Store, db
from permissions import supply_chain_required

capacities_bp = Blueprint("capacities", __name__)


def capacity_list():
    values = {}
    for row in BrandCapacity.query.all():
        values[(row.store_id, row.brand_group)] = row.capacity

    stocked_pairs = {
        tuple(row)
        for row in db.session.query(StockSnapshot.store_id, StockSnapshot.brand, StockSnapshot.segment)
        .filter(StockSnapshot.category == "FOOTWEAR", StockSnapshot.quantity > 0)
        .all()
    }

    stores = Store.query.filter(Store.type == "store").order_by(Store.name).all()
    result = []

    for store in stores:
        if store.location_code in HIDDEN_LOCATION_CODES:
            continue
        capacities = []
        for group in CAPACITY_GROUPS:
            if not any((store.id, *pair) in stocked_pairs for pair in capacity_group_pairs(group)):
                continue
            capacities.append(
                {
                    "brand_group": group,
                    "capacity": values.get((store.id, group)),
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
    return render_template(
        "edit-capacities.html",
        can_edit_total=current_user.role == "admin",
        editable_groups=current_user.editable_groups(),
    )


@capacities_bp.route("/capacities", methods=["GET"])
@supply_chain_required
def show_capacities():
    stores = capacity_list()
    if current_user.brand_scope is not None:
        for store in stores:
            store["capacities"] = [
                row for row in store["capacities"]
                if current_user.can_edit_group(row["brand_group"])
            ]
        stores = [store for store in stores if store["capacities"]]
    return jsonify(stores)


@capacities_bp.route("/capacities/<int:store_id>/<brand_group>", methods=["PUT"])
@supply_chain_required
def update_capacities(store_id, brand_group):
    if (
        not 1 <= store_id <= 2_147_483_647
        or brand_group not in CAPACITY_GROUPS
        or db.session.get(Store, store_id) is None
    ):
        return jsonify({"error": "wrong store/brand group"}), 404

    if not current_user.can_edit_group(brand_group):
        return jsonify({"error": "you can only change your own brands"}), 403

    new_capacity, error = read_capacity(request.get_json(silent=True))
    if error:
        return error

    row = BrandCapacity.query.filter_by(store_id=store_id, brand_group=brand_group).first()
    if row:
        row.capacity = new_capacity
    else:
        row = BrandCapacity(store_id=store_id, brand_group=brand_group, capacity=new_capacity)
        db.session.add(row)
    try:
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save capacity")
        db.session.rollback()
        return {"error": "Could not save capacity. Please try again."}, 500
    return jsonify({"brand_group": row.brand_group, "capacity": row.capacity})
