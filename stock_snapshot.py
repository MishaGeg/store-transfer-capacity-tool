from datetime import datetime
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile

from defusedxml.common import DefusedXmlException
from flask import Blueprint, current_app, jsonify, render_template, request
from openpyxl import load_workbook
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from models import StockSnapshot, Store, db
from permissions import supply_chain_required

CAT_1_COL = 0
BRAND_1_COL = 3
ST_COL = 4
SEGMENT_COL = 5
QTY_COL = 6


stock_snapshot_bp = Blueprint("snapshot", __name__)

@stock_snapshot_bp.route("/last-stock-update")
@supply_chain_required
def last_stock_update():
    latest = db.session.query(func.max(StockSnapshot.snapshot_date)).scalar()
    return jsonify({
        "last_updated": latest.strftime("%d.%m.%Y %H:%M") if latest else None
    })

@stock_snapshot_bp.route("/import-stock", methods=["GET", "POST"])
@supply_chain_required
def import_stock():
    if request.method == "POST":
        file = request.files.get("file")
        try:
            sheet, store_lookup = read_stock_data(file)
        except ValueError as e:
            return jsonify({"error": str(e)}), 400
        try:
            processed, skipped, totals = validate_stock_data(sheet, store_lookup)
        except (BadZipFile, ParseError, DefusedXmlException, ValueError, KeyError, TypeError, IndexError, OSError):
            return {"error": "Could not read workbook. Upload a valid .xlsx file."}, 400
        finally:
            sheet.parent.close()
        if not totals:
            return jsonify({
                "error": "ფაილში ვალიდური სტრიქონი ვერ მოიძებნა. მარაგი არ შეცვლილა.",
                "skipped": skipped,
            }), 400
        try:
            write_stock_data(totals)
        except SQLAlchemyError:
            return {"error": "Could not save stock. Please try again."}, 500
        return jsonify({"processed": processed, "skipped": skipped})
    return render_template("import.html")


@stock_snapshot_bp.route("/current-stock", methods=["GET"])
@supply_chain_required
def current_stock():
    result =  [
        {
        "store_id": snapshot.store_id, 
        "brand": snapshot.brand , 
        "category": snapshot.category, 
        "segment": snapshot.segment,
        "quantity": snapshot.quantity,
        "store_name": store.name,
        }
    for snapshot, store in db.session.query(StockSnapshot, Store).join(Store, StockSnapshot.store_id == Store.id).all()]
    return jsonify(result)

def read_stock_data(file):
    if not file or not file.filename.endswith(".xlsx"):
        raise ValueError("ფაილი უნდა იყოს .xlsx ფორმატში")
    workbook = load_workbook(file, data_only=True)
    sheet = workbook.active
    store_lookup = {store.name: store.id for store in Store.query.all()}
    return(sheet, store_lookup)
       
def validate_stock_data(sheet, store_lookup):
    processed = 0
    skipped = []
    totals = {}
    for row_num, row in enumerate(sheet.iter_rows(min_row=2, values_only=True), start=2):
        category = row[CAT_1_COL]
        brand = row[BRAND_1_COL]
        st_name = row[ST_COL]
        quantity = row[QTY_COL]
        segment = row[SEGMENT_COL]

        category = str(category).strip().upper() if category is not None else ""
        segment = str(segment).strip().upper() if segment is not None else ""
        brand = str(brand).strip().upper() if brand is not None else ""
        
        if category not in {"FOOTWEAR", "SLIPPERS"}:
            continue
        if segment not in {"ADULTS", "KIDS"}:
            continue
        if segment == "KIDS" and category != "FOOTWEAR":
            continue
        if quantity is None or str(quantity).strip() == "":
            skipped.append({"row": row_num, "reason": "ცარიელი რაოდენობა"})
            continue
        store_id = store_lookup.get(str(st_name).strip() if st_name else None)
        if store_id is None:
            skipped.append({"row": row_num, "reason": f"არასწორი მაღაზია: {st_name}"})
            continue
        if brand in {"", "-", "NO BRAND"}:
            skipped.append({"row": row_num, "reason": "ცარიელი ბრენდის დასახელება"})
            continue     
        try:
            key = (store_id, brand, category, segment)
            totals[key] = totals.get(key, 0) + int(quantity)
        except (TypeError, ValueError):
            skipped.append({"row": row_num, "reason": "არასწორი რაოდენობა"})
            continue
        processed += 1
    return(processed, skipped, totals)

def write_stock_data(totals):
    imported_at = datetime.now()
    try:
        StockSnapshot.query.delete()
        for (store_id, brand, category, segment), quantity in totals.items():
            db.session.add(StockSnapshot(
                store_id=store_id,
                brand=brand,
                category=category,
                segment=segment,
                quantity=quantity,
                snapshot_date=imported_at,
            ))
        db.session.commit()
    except SQLAlchemyError:
        current_app.logger.exception("Could not save stock")
        db.session.rollback()
        raise
