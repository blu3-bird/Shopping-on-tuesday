"""Command line tasks for the shop.

Each task runs with `flask <name>`. The `Release stale orders` workflow runs
the stale-order task once an hour.
"""

import click


def register_cli(app):
    """Add the shop tasks to the Flask command line."""

    @app.cli.command('release-stale-orders')
    @click.option('--hours', default=48, show_default=True, type=int,
                  help='Age in hours after which an unpaid order lets its stock go.')
    def release_stale_orders_command(hours):
        """Give back the stock of unpaid orders older than HOURS."""
        from app.services.stock import release_stale_orders

        released = release_stale_orders(hours=hours)
        click.echo(f'Released stock for {released} order(s).')
