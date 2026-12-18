from sqlalchemy.orm import sessionmaker, selectinload
from sqlalchemy import select
from Base import Invoice, InvoiceItem, Product
from ProductRepository import ProductRepository
from InvoiceRepository import InvoiceRepository


class ResourceNotFoundError(ValueError):
    pass


class InvoiceDetailRepository:
    UPDATABLE_FIELDS = {
        "product_id",
        "quantity"
    }

    def __init__ (self, session_factory: sessionmaker):
        self.session_factory = session_factory

    def valid_invoice(self, invoice_id) -> bool:
        with self.session_factory() as session:
            return session.get(Invoice, invoice_id) is not None

    def valid_product(self, product_id = int) -> bool:
        with self.session_factory() as session:
            return session.get(Product, product_id) is not None

    def get_existence(self, product_id = int) -> int:
        with self.session_factory() as session:
            product=  session.get(Product, product_id)
            if product is not None:
                return product.quantity
            else:
                return -1

    def get_quantities(
        self,
        invoice_id: int,
        items: list[dict],
        old_quantities: dict[int, int] | None = None,
    ):
        quantities = {}
        for item in items:
            if "product_id" not in item or "quantity" not in item:
                raise ValueError("Each item must have a product id and quantity")
            product_id = item["product_id"]
            quantity = item["quantity"]

            if not self.valid_product(product_id):
                raise ResourceNotFoundError(f"Product with id {product_id} not found")

            if not isinstance(quantity, int) or quantity <= 0:
                raise ValueError("Quantity must be a positive integer")

            quantities[product_id] = quantities.get(product_id, 0) + quantity

        old_quantities = old_quantities or {}
        for product_id, quantity in quantities.items():
            existing_quantity = self.get_existence(product_id)
            if existing_quantity == -1:
                raise ResourceNotFoundError("Invalid product id")
            available_quantity = existing_quantity + old_quantities.get(product_id, 0)
            if available_quantity < quantity:
                return "Insufficient stock"

        return quantities

    def _recalculate_amount(self, invoice: Invoice) -> None:
        invoice.amount = sum(
            item.calculate_subtotal for item in invoice.items
        )

    def _recalculate_inventory(self, product: Product, quantity: int, old_quantity: int = 0) -> None:
        product.quantity = product.quantity - quantity + old_quantity

    def create(self, invoice_id: int, items: list[dict]) -> list[InvoiceItem] | None | str:
        with self.session_factory() as session:
            if self.valid_invoice(invoice_id):
                quantities = self.get_quantities(invoice_id,items)
                if isinstance(quantities, str):
                    return quantities
                invoice_items = []
                for product_id, quantity in quantities.items():
                    invoice_item = InvoiceItem(invoice_id=invoice_id, 
                                               product_id=product_id, 
                                               quantity=quantity)
                    session.add(invoice_item)
                    invoice_items.append(invoice_item)
                    self._recalculate_inventory(session.get(Product, product_id),quantity)

                self._recalculate_amount(session.get(Invoice, invoice_id))
                session.commit()
                result = [{
                    "invoice_id": invoice_item.invoice_id,
                    "product_id": invoice_item.product_id,
                    "quantity": invoice_item.quantity
                } for invoice_item in invoice_items]
                return result
            else:
                return None

    def update(self, invoice_id: int, item_id: int, **kargs) -> Invoice | None | str:
        with self.session_factory() as session:
            item = session.scalar(
                select(InvoiceItem).where(
                    InvoiceItem.id == item_id,
                    InvoiceItem.invoice_id == invoice_id,
                )
            )

            if not item:
                raise ResourceNotFoundError("Item not found")

            old_product_id = item.product_id
            old_quantity = item.quantity

            for key, value in kargs.items():
                if key not in self.UPDATABLE_FIELDS:
                    raise ValueError(f"Field {key} is not updatable")

                if key == "quantity":
                    if not isinstance(value, int) or value <= 0:
                        raise ValueError("Quantity must be positive integer")
                if key == "product_id":
                    if not session.get(Product,value):
                        raise ResourceNotFoundError("Product Not Found")

                setattr(item, key,value)

            old_product = session.get(Product, old_product_id)
            new_product = session.get(Product, item.product_id)
            if old_product is None or new_product is None:
                raise ResourceNotFoundError("Invalid product id")
            available_quantity = new_product.quantity
            if old_product_id == item.product_id:
                available_quantity += old_quantity
            if available_quantity < item.quantity:
                return "Insufficient stock"

            self._recalculate_amount(session.get(Invoice, invoice_id))
            if old_product_id == item.product_id:
                self._recalculate_inventory(new_product, item.quantity, old_quantity)
            else:
                old_product.quantity += old_quantity
                new_product.quantity -= item.quantity
            
            session.commit()
            session.refresh(item)

            result = {
                "invoice_id": item.invoice_id,
                "product_id": item.product_id,
                "product_name": item.product.name,
                "quantity": item.quantity,
                "subtotal": item.calculate_subtotal
            }

            return result


    def replace_items(self, invoice_id: int, items:list[dict]) -> list[InvoiceItem] | None:
        with self.session_factory() as session:
            invoice = session.scalar(
                select(Invoice)
                .options(
                    selectinload(Invoice.items)
                    .selectinload(InvoiceItem.product)
                )
                .where(Invoice.id == invoice_id)
            )

            if invoice is None:
                raise ResourceNotFoundError(f"Invoice {invoice_id} not found")


            old_quantities = {}
            for item in invoice.items:
                old_quantities[item.product_id] = (
                    old_quantities.get(item.product_id, 0) + item.quantity
                )

            quantities = self.get_quantities(invoice_id, items, old_quantities)

            if isinstance(quantities, str):
                return quantities

            # Remove existing invoice lines.
            invoice.items.clear()
            session.flush()

            created_items = []

            for product_id, quantity in quantities.items():
                product = session.get(Product, product_id)

                invoice_item = InvoiceItem(
                    invoice=invoice,
                    product=product,
                    quantity=quantity
                )
                session.add(invoice_item)
                created_items.append(invoice_item)

            for product_id in old_quantities.keys() | quantities.keys():
                product = session.get(Product, product_id)
                self._recalculate_inventory(
                    product,
                    quantities.get(product_id, 0),
                    old_quantities.get(product_id, 0),
                )

            session.flush()
            self._recalculate_amount(invoice)
            
            session.commit()
            result = [{
                "invoice_id": item.invoice_id,
                "product_id": item.product_id,
                "product_name": item.product.name,
                "quantity": item.quantity,
                "subtotal": item.calculate_subtotal
                }
                for item in created_items
                ]
            return result

    def get_by_invoice_id(self, invoice_id: int) -> list[InvoiceItem] | None:
        with self.session_factory() as session:
            statement = (
                select(InvoiceItem)
                .options(
                    selectinload(InvoiceItem.product)
                )
                .where(InvoiceItem.invoice_id == invoice_id)
            )
            result = session.scalars(statement).all()
            if not result or len(result) == 0 or result is None:
                raise ResourceNotFoundError(f"No items found for invoice {invoice_id}")
            list_of_items = [{
                "invoice_id": item.invoice_id,
                "product_id": item.product_id,
                "product_name": item.product.name,
                "quantity": item.quantity,
                "subtotal": item.calculate_subtotal
            } for item in result]
            return list_of_items
                    
