from datetime import date
from typing import Literal

from fastapi import FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

app = FastAPI()


# ----- Schemas -----
class AssetCreate(BaseModel):
    serial_number: str = Field(..., min_length=1)
    model: str = Field(..., min_length=2, max_length=255)
    stock_available: int = Field(..., ge=0)
    status: Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"]


class AllocationCreate(BaseModel):
    asset_id: int
    employee_email: str = Field(..., pattern=r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+$")
    allocated_quantity: int = Field(..., gt=0)
    start_date: date
    duration_months: int = Field(..., ge=1, le=12)


# ----- In-memory data -----
assets = [
    {"id": 1, "serial_number": "SN-MAC-01", "model": "MacBook Pro M3", "stock_available": 5, "status": "READY"},
    {"id": 2, "serial_number": "SN-DELL-02", "model": "Dell UltraSharp 27", "stock_available": 10, "status": "READY"},
    {"id": 3, "serial_number": "SN-THINK-03", "model": "ThinkPad X1 Carbon", "stock_available": 0, "status": "REPAIRING"},
]

allocations = [
    {
        "id": 1,
        "asset_id": 1,
        "employee_email": "dev.nguyen@company.com",
        "allocated_quantity": 1,
        "start_date": "2026-07-01",
        "duration_months": 12,
    }
]


# ----- Helpers -----
def find_asset_by_id(asset_id: int):
    for item in assets:
        if item["id"] == asset_id:
            return item
    return None


def generate_next_id(items: list) -> int:
    if not items:
        return 1
    return max(item["id"] for item in items) + 1


# ----- Asset endpoints -----
@app.get("/assets", tags=["Assets"], status_code=status.HTTP_200_OK)
def get_assets(
    keyword: str | None = None,
    asset_status: Literal["READY", "ALLOCATED", "REPAIRING", "SCRAPPED"] | None = Query(None, alias="status"),
    min_stock: int | None = None,
):
    result = assets

    if keyword:
        kw = keyword.lower()
        result = [a for a in result if kw in a["serial_number"].lower() or kw in a["model"].lower()]

    if asset_status:
        result = [a for a in result if a["status"] == asset_status]

    if min_stock is not None:
        result = [a for a in result if a["stock_available"] >= min_stock]

    return {
        "status": "success",
        "message": "get assets list success",
        "data": result,
    }


@app.get("/assets/{asset_id}", tags=["Assets"], status_code=status.HTTP_200_OK)
def get_asset(asset_id: int):
    asset = find_asset_by_id(asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    return {
        "status": "success",
        "message": "get asset success",
        "data": asset,
    }


@app.post("/assets", tags=["Assets"], status_code=status.HTTP_201_CREATED)
def create_asset(payload: AssetCreate):
    serial_exists = any(a["serial_number"] == payload.serial_number for a in assets)
    if serial_exists:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Serial number already exists")

    new_asset = payload.model_dump()
    new_asset["id"] = generate_next_id(assets)
    assets.append(new_asset)

    return {
        "status": "success",
        "message": "create asset success",
        "data": new_asset,
    }


@app.put("/assets/{asset_id}", tags=["Assets"], status_code=status.HTTP_200_OK)
def update_asset(asset_id: int, payload: AssetCreate):
    asset = find_asset_by_id(asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    serial_exists = any(a["serial_number"] == payload.serial_number and a["id"] != asset_id for a in assets)
    if serial_exists:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Serial number already exists")

    asset.update(payload.model_dump())

    return {
        "status": "success",
        "message": "update asset success",
        "data": asset,
    }


@app.delete("/assets/{asset_id}", tags=["Assets"], status_code=status.HTTP_200_OK)
def delete_asset(asset_id: int):
    asset = find_asset_by_id(asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    assets.remove(asset)

    return {
        "status": "success",
        "message": "delete asset success",
        "data": asset,
    }


# ----- Allocation endpoints -----
@app.get("/allocations", tags=["Allocations"], status_code=status.HTTP_200_OK)
def get_allocations():
    return {
        "status": "success",
        "message": "get allocation list success",
        "data": allocations,
    }


@app.post("/allocations", tags=["Allocations"], status_code=status.HTTP_201_CREATED)
def create_allocation(payload: AllocationCreate):
    asset = find_asset_by_id(payload.asset_id)
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Asset not found")

    if asset["status"] != "READY":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Asset is not ready for allocation")

    if payload.allocated_quantity > asset["stock_available"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Allocated quantity exceeds available stock",
        )

    new_allocation = payload.model_dump()
    new_allocation["start_date"] = payload.start_date.isoformat()
    new_allocation["id"] = generate_next_id(allocations)
    allocations.append(new_allocation)

    return {
        "status": "success",
        "message": "create allocation success",
        "data": new_allocation,
    }