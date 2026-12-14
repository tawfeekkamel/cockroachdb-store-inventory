"""Rich CLI interface for managing and demonstrating the Commercial Store on CockroachDB."""

from __future__ import annotations

import uuid
from decimal import Decimal
from uuid import UUID

import click
from rich.console import Console
from rich.table import Table

from app.db.pool import FailoverConnectionManager
from app.db.resilience import TransactionMetrics
from app.repository import StoreRepository
from app.seed import seed_database

console = Console()


def _make_repo() -> tuple[FailoverConnectionManager, TransactionMetrics, StoreRepository]:
    mgr = FailoverConnectionManager()
    mgr.open()
    met = TransactionMetrics()
    return mgr, met, StoreRepository(mgr, met)


@click.group()
def cli() -> None:
    """Commercial Store Inventory System CLI (CockroachDB v23.1 + Psycopg 3)."""


@cli.command()
def seed() -> None:
    """Populate sample users, sellers, categories, addresses, and products."""
    mgr, _met, repo = _make_repo()
    try:
        summary = seed_database(repo)
        console.print("[bold green]Database seeded successfully:[/]", summary)
    finally:
        mgr.close()


@cli.group()
def cluster() -> None:
    """Cluster status and HAProxy load-balancing verification."""


@cluster.command("status")
@click.option("--probes", default=9, show_default=True, help="Connections to open to verify HAProxy round-robin.")
def cluster_status(probes: int) -> None:
    """Show CockroachDB gossip nodes, table counts, and HAProxy node distribution."""
    mgr, _met, repo = _make_repo()
    try:
        info = repo.get_cluster_info()
        node_table = Table(title="CockroachDB Cluster Nodes")
        node_table.add_column("Node ID", style="cyan")
        node_table.add_column("Address")
        node_table.add_column("Live", style="green")
        for n in info["gossip_nodes"]:
            node_table.add_row(str(n["node_id"]), str(n["address"]), str(n["is_live"]))
        console.print(node_table)

        counts_table = Table(title="Store Table Row Counts")
        for col in info["table_counts"]:
            counts_table.add_column(col)
        counts_table.add_row(*[str(v) for v in info["table_counts"].values()])
        console.print(counts_table)

        # Open fresh connections (bypassing pooled reuse) to confirm HAProxy distributes traffic
        import psycopg

        hits: dict[int, int] = {}
        for _ in range(probes):
            with psycopg.connect(mgr.active_dsn) as c:
                nid = int(c.execute("SELECT crdb_internal.node_id()").fetchone()[0])
                hits[nid] = hits.get(nid, 0) + 1
        console.print(f"[bold]HAProxy round-robin across {probes} fresh connections:[/] {dict(sorted(hits.items()))}")
    finally:
        mgr.close()


@cli.group()
def users() -> None:
    """Manage store users."""


@users.command("list")
def users_list() -> None:
    mgr, _met, repo = _make_repo()
    try:
        rows = repo.list_users()
        table = Table(title="Users")
        table.add_column("User ID")
        table.add_column("Name")
        table.add_column("Email")
        table.add_column("Role")
        for u in rows:
            table.add_row(str(u["user_id"]), f"{u['first_name']} {u['last_name']}", u["email"], u["role"])
        console.print(table)
    finally:
        mgr.close()


@users.command("create")
@click.option("--first-name", required=True)
@click.option("--last-name", required=True)
@click.option("--email", required=True)
@click.option("--password", default="pass1234", show_default=True)
@click.option("--role", type=click.Choice(["customer", "seller", "admin"]), default="customer")
def users_create(first_name: str, last_name: str, email: str, password: str, role: str) -> None:
    mgr, _met, repo = _make_repo()
    try:
        u = repo.create_user(
            first_name=first_name, last_name=last_name, email=email, password=password, role=role
        )
        console.print("[green]Created user:[/]", u)
    finally:
        mgr.close()


@cli.group()
def products() -> None:
    """Browse and manage products and inventory."""


@products.command("list")
def products_list() -> None:
    mgr, _met, repo = _make_repo()
    try:
        rows = repo.list_products()
        table = Table(title="Catalog & Live Inventory")
        table.add_column("Product ID")
        table.add_column("Name")
        table.add_column("Category")
        table.add_column("Price", justify="right")
        table.add_column("Stock", justify="right")
        for p in rows:
            table.add_row(
                str(p["product_id"]),
                p["product_name"],
                p["category_name"],
                f"${p['price']}",
                str(p["quantity"]),
            )
        console.print(table)
    finally:
        mgr.close()


@products.command("restock")
@click.argument("product_id")
@click.argument("delta", type=int)
def products_restock(product_id: str, delta: int) -> None:
    mgr, _met, repo = _make_repo()
    try:
        updated = repo.restock_inventory(UUID(product_id), delta)
        console.print("[green]Updated inventory:[/]", updated)
    finally:
        mgr.close()


@cli.group()
def cart() -> None:
    """Inspect and update customer carts."""


@cart.command("show")
@click.argument("user_id")
def cart_show(user_id: str) -> None:
    mgr, _met, repo = _make_repo()
    try:
        c = repo.get_cart_details(UUID(user_id))
        console.print(c)
    finally:
        mgr.close()


@cart.command("add")
@click.argument("user_id")
@click.argument("product_id")
@click.argument("quantity", type=int)
def cart_add(user_id: str, product_id: str, quantity: int) -> None:
    mgr, _met, repo = _make_repo()
    try:
        res = repo.upsert_cart_item(UUID(user_id), UUID(product_id), quantity)
        console.print("[green]Cart item updated:[/]", res)
    finally:
        mgr.close()


@cli.group()
def orders() -> None:
    """Place, inspect, and cancel orders."""


@orders.command("place")
@click.option("--user-id", required=True)
@click.option("--address-id", required=True)
@click.option("--product-id", required=False, help="Omit with --from-cart to checkout active cart.")
@click.option("--quantity", default=1, show_default=True, type=int)
@click.option("--from-cart", is_flag=True, default=False)
@click.option("--idempotency-key", default=None)
@click.option("--payment-method", default="card", show_default=True)
def orders_place(
    user_id: str,
    address_id: str,
    product_id: str | None,
    quantity: int,
    from_cart: bool,
    idempotency_key: str | None,
    payment_method: str,
) -> None:
    mgr, _met, repo = _make_repo()
    try:
        idem = UUID(idempotency_key) if idempotency_key else uuid.uuid4()
        items = [] if from_cart else [{"product_id": UUID(product_id), "quantity": quantity, "discount": Decimal("0.00")}]
        result = repo.place_order(
            user_id=UUID(user_id),
            address_id=UUID(address_id),
            payment_method=payment_method,
            from_cart=from_cart,
            items=items,
            idempotency_key=idem,
        )
        console.print("[bold green]Order result:[/]", result)
    finally:
        mgr.close()


@orders.command("show")
@click.argument("order_id")
def orders_show(order_id: str) -> None:
    mgr, _met, repo = _make_repo()
    try:
        console.print(repo.get_order(UUID(order_id)))
    finally:
        mgr.close()


@orders.command("cancel")
@click.argument("order_id")
def orders_cancel(order_id: str) -> None:
    mgr, _met, repo = _make_repo()
    try:
        console.print(repo.cancel_order(UUID(order_id)))
    finally:
        mgr.close()


@cli.command()
def demo() -> None:
    """Run a quick end-to-end CRUD + Checkout + Idempotency + Metrics walkthrough."""
    mgr, met, repo = _make_repo()
    try:
        summary = seed_database(repo)
        buyer_id = UUID(summary["buyer1_id"])
        addr_id = UUID(summary["buyer1_address_id"])
        products = repo.list_products(limit=2)
        p0 = products[0]
        before_stock = p0["quantity"]

        repo.upsert_cart_item(buyer_id, p0["product_id"], 2)
        idem = uuid.uuid4()
        order1 = repo.place_order(user_id=buyer_id, address_id=addr_id, from_cart=True, idempotency_key=idem)
        order2 = repo.place_order(user_id=buyer_id, address_id=addr_id, from_cart=False, items=[{"product_id": p0["product_id"], "quantity": 2}], idempotency_key=idem)
        after_stock = repo.get_product(p0["product_id"])["quantity"]

        console.print(f"[bold cyan]Product:[/] {p0['product_name']} | Stock: {before_stock} -> {after_stock}")
        console.print(f"[bold green]First Checkout:[/] order_id={order1['order_id']} replay={order1['idempotent_replay']}")
        console.print(f"[bold yellow]Replay Checkout (same idempotency_key):[/] order_id={order2['order_id']} replay={order2['idempotent_replay']}")
        console.print("[bold]Resilience Metrics:[/]", met.snapshot())
    finally:
        mgr.close()


if __name__ == "__main__":
    cli()
