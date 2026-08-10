from datetime import datetime, time, timezone

from fastapi import APIRouter, Depends, Form, Query, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_session, require_admin
from app.core.models import Order, OrderStatus, Product, ProductVariant, Stock

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])
templates = Jinja2Templates(directory="app/api/templates")


@router.get("/", response_class=HTMLResponse)
async def dashboard(request: Request, session: AsyncSession = Depends(get_session)) -> HTMLResponse:
    """Today's orders/revenue/profit — the whole MVP dashboard (TZ §52-58)."""
    today_start = datetime.combine(datetime.now(timezone.utc).date(), time.min, tzinfo=timezone.utc)
    orders = await session.scalars(
        select(Order)
        .where(Order.status != OrderStatus.CANCELLED, Order.created_at >= today_start)
        .options(selectinload(Order.items))
    )
    orders = list(orders)
    paid = [o for o in orders if o.status in (OrderStatus.PAID, OrderStatus.DELIVERED, OrderStatus.REFUNDED)]
    stats = {
        "orders_total": len(orders),
        "orders_paid": len(paid),
        "revenue": sum(o.revenue for o in paid),
        "profit": sum(o.profit for o in paid),
    }
    return templates.TemplateResponse(request, "dashboard.html", {"stats": stats})


@router.get("/products", response_class=HTMLResponse)
async def list_products(request: Request, session: AsyncSession = Depends(get_session)) -> HTMLResponse:
    products = await session.scalars(
        select(Product).options(selectinload(Product.variants).selectinload(ProductVariant.stock)).order_by(Product.sort_order, Product.id)
    )
    return templates.TemplateResponse(request, "products.html", {"products": list(products)})


@router.get("/products/new", response_class=HTMLResponse)
async def new_product_form(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(request, "product_form.html", {"product": None})


@router.post("/products/new")
async def create_product(
    sku: str = Form(...),
    title: str = Form(...),
    description: str = Form(""),
    category: str = Form("ai"),
    session: AsyncSession = Depends(get_session),
) -> RedirectResponse:
    product = Product(sku=sku, title=title, description=description, category=category)
    session.add(product)
    await session.commit()
    return RedirectResponse(url="/admin/products", status_code=303)


@router.get("/products/{product_id}/edit", response_class=HTMLResponse)
async def edit_product_form(
    product_id: int, request: Request, session: AsyncSession = Depends(get_session)
) -> HTMLResponse:
    product = await session.scalar(
        select(Product)
        .where(Product.id == product_id)
        .options(selectinload(Product.variants).selectinload(ProductVariant.stock))
    )
    return templates.TemplateResponse(request, "product_form.html", {"product": product})


@router.post("/products/{product_id}/edit")
async def update_product(
    product_id: int,
    title: str = Form(...),
    description: str = Form(""),
    category: str = Form("ai"),
    is_active: bool = Form(False),
    session: AsyncSession = Depends(get_session),
) -> RedirectResponse:
    product = await session.get(Product, product_id)
    if product:
        product.title = title
        product.description = description
        product.category = category
        product.is_active = is_active
        await session.commit()
    return RedirectResponse(url="/admin/products", status_code=303)


@router.post("/products/{product_id}/delete")
async def delete_product(product_id: int, session: AsyncSession = Depends(get_session)) -> RedirectResponse:
    product = await session.get(Product, product_id)
    if product:
        await session.delete(product)
        await session.commit()
    return RedirectResponse(url="/admin/products", status_code=303)


@router.post("/products/{product_id}/variants/new")
async def create_variant(
    product_id: int,
    name: str = Form(...),
    price: float = Form(...),
    cost: float = Form(...),
    quantity: int = Form(0),
    session: AsyncSession = Depends(get_session),
) -> RedirectResponse:
    variant = ProductVariant(product_id=product_id, name=name, price=price, cost=cost)
    session.add(variant)
    await session.flush()
    session.add(Stock(variant_id=variant.id, quantity=quantity))
    await session.commit()
    return RedirectResponse(url=f"/admin/products/{product_id}/edit", status_code=303)


@router.post("/variants/{variant_id}/edit")
async def update_variant(
    variant_id: int,
    name: str = Form(...),
    price: float = Form(...),
    cost: float = Form(...),
    quantity: int = Form(0),
    is_active: bool = Form(False),
    session: AsyncSession = Depends(get_session),
) -> RedirectResponse:
    variant = await session.scalar(
        select(ProductVariant).where(ProductVariant.id == variant_id).options(selectinload(ProductVariant.stock))
    )
    if variant:
        variant.name = name
        variant.price = price
        variant.cost = cost
        variant.is_active = is_active
        if variant.stock:
            variant.stock.quantity = quantity
        else:
            session.add(Stock(variant_id=variant.id, quantity=quantity))
        await session.commit()
        product_id = variant.product_id
    else:
        product_id = 0
    return RedirectResponse(url=f"/admin/products/{product_id}/edit", status_code=303)


@router.post("/variants/{variant_id}/delete")
async def delete_variant(variant_id: int, session: AsyncSession = Depends(get_session)) -> RedirectResponse:
    variant = await session.get(ProductVariant, variant_id)
    product_id = variant.product_id if variant else 0
    if variant:
        await session.delete(variant)
        await session.commit()
    return RedirectResponse(url=f"/admin/products/{product_id}/edit", status_code=303)


@router.get("/orders", response_class=HTMLResponse)
async def list_orders(
    request: Request,
    status_filter: str | None = Query(None, alias="status"),
    session: AsyncSession = Depends(get_session),
) -> HTMLResponse:
    query = select(Order).options(selectinload(Order.items), selectinload(Order.customer)).order_by(Order.created_at.desc())
    if status_filter:
        query = query.where(Order.status == OrderStatus(status_filter))
    orders = await session.scalars(query.limit(200))
    return templates.TemplateResponse(
        request,
        "orders.html",
        {"orders": list(orders), "statuses": list(OrderStatus), "current_status": status_filter},
    )
