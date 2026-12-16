from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, render_template, request
from flask_login import current_user, login_required
from sqlalchemy import func, tuple_
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import aliased

from catalog import (
    CAPACITY_GROUPS,
    HIDDEN_LOCATION_CODES,
    TOTAL_ONLY_GROUPS,
    TRANSFER_GROUPS,
    capacity_group_of,
    capacity_group_pairs,
)
from models import BrandCapacity, PlannedTransfer, StockSnapshot, Store, db
from permissions import supply_chain_required

transfers_bp = Blueprint("transfers", __name__)

SOURCE_ONLY_LOCATION_CODES = {"WH-GAMARJ"}


@transfers_bp.route("/transfers-page")
@supply_chain_required
def transfers_page():
    brand_groups = [group for group in TRANSFER_GROUPS if current_user.can_plan(group)]
    total_only = [group for group in brand_groups if capacity_group_of(group) in TOTAL_ONLY_GROUPS]
    return render_template(
        "transfers.html",
        brand_groups=brand_groups,
        total_only_groups=total_only,
        user_id=current_user.id,
    )


def store_data(store):
    return {"id": store.id, "name": store.name, "type": store.type}


@transfers_bp.route("/transfer-options")
@supply_chain_required
def transfer_options():
    brand_group = request.args.get("brand_group", "").strip().upper()
    if brand_group not in TRANSFER_GROUPS:
        return jsonify({"error": "valid brand group is required"}), 400
    if not current_user.can_plan(brand_group):
        return jsonify({"error": "you can only plan your own brands"}), 403

    stock_rows = (
        db.session.query(StockSnapshot.store_id)
        .filter(
            tuple_(StockSnapshot.brand, StockSnapshot.segment).in_(TRANSFER_GROUPS[brand_group]),
            StockSnapshot.category == "FOOTWEAR",
            StockSnapshot.quantity > 0,
        )
        .distinct()
        .all()
    )

    source_ids = set()
    for row in stock_rows:
        source_ids.add(row.store_id)

    capacity_group = capacity_group_of(brand_group)
    capacity_rows = BrandCapacity.query.filter_by(brand_group=capacity_group).all()
    capacities = {}
    for capacity in capacity_rows:
        capacities[capacity.store_id] = capacity

    stock_by_store = dict(
        db.session.query(StockSnapshot.store_id, func.sum(StockSnapshot.quantity))
        .filter(StockSnapshot.category == "FOOTWEAR")
        .group_by(StockSnapshot.store_id)
        .all()
    )
    inbound_by_store = dict(
        db.session.query(PlannedTransfer.to_store_id, func.sum(PlannedTransfer.quantity))
        .filter(recent_transfer_filter())
        .group_by(PlannedTransfer.to_store_id)
        .all()
    )

    stores = Store.query.order_by(Store.name).all()
    sources = []
    destinations = []

    for store in stores:
        if store.location_code in HIDDEN_LOCATION_CODES:
            continue

        is_warehouse = store.type == "warehouse"

        if store.id in source_ids or is_warehouse:
            sources.append(store_data(store))

        if store.location_code in SOURCE_ONLY_LOCATION_CODES:
            continue

        capacity = capacities.get(store.id)

        if is_warehouse or (capacity is not None and capacity.capacity > 0):
            destination = store_data(store)
            if capacity is not None:
                destination["free_space"] = available_space(capacity)
                destination["capacity"] = capacity.capacity
            else:

                destination["free_space"] = None
                destination["capacity"] = None
            destination["total_free_space"] = total_free_space(store, stock_by_store, inbound_by_store)
            destination["total_capacity"] = store.total_capacity
            destinations.append(destination)

    return jsonify({"sources": sources, "destinations": destinations})


def recent_transfer_filter():
    cutoff = datetime.now() - timedelta(days=5)
    return PlannedTransfer.submitted_at > cutoff


def available_space(capacity_row):
    incoming_transfers = PlannedTransfer.query.filter(
        recent_transfer_filter(),
        PlannedTransfer.to_store_id == capacity_row.store_id,
        PlannedTransfer.brand_group.in_(CAPACITY_GROUPS[capacity_row.brand_group]),
    ).all()

    recent_transfers = 0
    for transfer in incoming_transfers:
        recent_transfers += transfer.quantity

    stock_rows = StockSnapshot.query.filter(
        StockSnapshot.store_id == capacity_row.store_id,
        StockSnapshot.category == "FOOTWEAR",
        tuple_(StockSnapshot.brand, StockSnapshot.segment).in_(
            capacity_group_pairs(capacity_row.brand_group)
        ),
    ).all()

    current_stock = 0
    for stock in stock_rows:
        current_stock += stock.quantity

    return capacity_row.capacity - current_stock - recent_transfers


def total_free_space(store, stock_by_store, inbound_by_store):
    if store.total_capacity is None:
        return None
    current_stock = stock_by_store.get(store.id, 0)
    recent_transfers = inbound_by_store.get(store.id, 0)
    return store.total_capacity - current_stock - recent_transfers


def own_brand_filter(query):
    if current_user.brand_scope is None:
        return query
    groups = [group for group in TRANSFER_GROUPS if current_user.can_plan(group)]
    return query.filter(PlannedTransfer.brand_group.in_(groups))


@transfers_bp.route("/transfers", methods=["POST"])
@supply_chain_required
def create_transfers():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "JSON body must be an object"}), 400
    transfer_list = data.get("transfers")
    if not isinstance(transfer_list, list):
        return jsonify({"error": "transfers must be a list"}), 400
    existing_store_ids = {store.id for store in Store.query.all()}
    errors = []
    successful_transfers = []
    required = ("brand_group", "quantity", "from_store_id", "to_store_id")
    for row_num, t in enumerate(transfer_list):
        if not isinstance(t, dict):
            errors.append({"index": row_num, "error": "row must be an object"})
            continue
        missing = False
        for key in required:
            if key not in t:
                missing = True
        if missing:
            errors.append({"index": row_num, "error": "missing data"})
            continue
        if not isinstance(t["quantity"], int) or isinstance(t["quantity"], bool):
            errors.append({"index": row_num, "error": "quantity must be an integer"})
            continue
        if not isinstance(t["brand_group"], str) or t["brand_group"] not in TRANSFER_GROUPS:
            errors.append({"index": row_num, "error": "invalid brand group"})
            continue
        if not current_user.can_plan(t["brand_group"]):
            errors.append({"index": row_num, "error": "you can only plan your own brands"})
            continue
        if not 1 <= t["quantity"] <= 2_147_483_647:
            errors.append({"index": row_num, "error": "quantity must be between 1 and 2147483647"})
            continue
        if (
            not isinstance(t["from_store_id"], int)
            or isinstance(t["from_store_id"], bool)
            or not isinstance(t["to_store_id"], int)
            or isinstance(t["to_store_id"], bool)
        ):
            errors.append({"index": row_num, "error": "store IDs must be integers"})
            continue
        if (
            t["from_store_id"] not in existing_store_ids
            or t["to_store_id"] not in existing_store_ids
        ):
            errors.append({"index": row_num, "error": "source or destination store does not exist"})
            continue
        if t["from_store_id"] == t["to_store_id"]:
            errors.append({"index": row_num, "error": "source and destination stores must differ"})
            continue
        new_transfer = PlannedTransfer(
            brand_group=t["brand_group"],
            quantity=t["quantity"],
            submitted_at=datetime.now(),
            from_store_id=t["from_store_id"],
            to_store_id=t["to_store_id"],
        )
        successful_transfers.append(new_transfer)
    try:
        for t in successful_transfers:
            db.session.add(t)
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save transfers")
        db.session.rollback()
        return {"error": "Could not save transfers. Please try again."}, 500
    if successful_transfers and errors:
        status_code = 207
    elif successful_transfers:
        status_code = 201
    else:
        status_code = 400
    return (
        jsonify(
            {
                "errors": errors,
                "created": [
                    {
                        "id": s.id,
                        "brand_group": s.brand_group,
                        "quantity": s.quantity,
                        "submitted_at": s.submitted_at.strftime("%Y-%m-%d %H:%M:%S"),
                        "from_store_id": s.from_store_id,
                        "to_store_id": s.to_store_id,
                    }
                    for s in successful_transfers
                ],
            }
        ),
        status_code,
    )


@transfers_bp.route("/transfers/<int:id>", methods=["DELETE"])
@supply_chain_required
def delete_transfer(id):
    if not 1 <= id <= 2_147_483_647:
        return jsonify({"error": "wrong transfer id"}), 404
    result = PlannedTransfer.query.filter_by(id=id).first()
    if not result:
        return jsonify({"error": "wrong transfer id"}), 404
    if not current_user.can_plan(result.brand_group):
        return jsonify({"error": "you can only delete your own brands"}), 403
    try:
        db.session.delete(result)
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not delete transfer")
        db.session.rollback()
        return {"error": "Could not delete transfer. Please try again."}, 500
    return jsonify({"deleted_id": id, "status": "success"}), 200


@transfers_bp.route("/transfers", methods=["GET"])
@supply_chain_required
def show_transfers():
    transfers = [
        {
            "id": s.id,
            "brand_group": s.brand_group,
            "quantity": s.quantity,
            "submitted_at": s.submitted_at.strftime("%Y-%m-%d %H:%M:%S"),
            "from_store_id": s.from_store_id,
            "to_store_id": s.to_store_id,
        }
        for s in own_brand_filter(PlannedTransfer.query.filter(recent_transfer_filter())).all()
    ]
    return jsonify(transfers)


@transfers_bp.route("/public-transfers")
@login_required
def public_transfers():
    return render_template("view-transfers.html")


@transfers_bp.route("/view-transfers", methods=["GET"])
@login_required
def view_transfers():

    FromStore = aliased(Store)
    ToStore = aliased(Store)
    query = (
        db.session.query(PlannedTransfer, FromStore, ToStore)
        .join(FromStore, PlannedTransfer.from_store_id == FromStore.id)
        .join(ToStore, PlannedTransfer.to_store_id == ToStore.id)
        .filter(recent_transfer_filter())
    )
    transfers = [
        {
            "id": s.id,
            "brand_group": s.brand_group,
            "quantity": s.quantity,
            "submitted_at": s.submitted_at.strftime("%Y-%m-%d %H:%M:%S"),
            "from_store_name": f.name,
            "to_store_name": t.name,
            "from_store_id": s.from_store_id,
            "to_store_id": s.to_store_id,
        }
        for s, f, t in own_brand_filter(query).all()
    ]
    return jsonify(transfers)
