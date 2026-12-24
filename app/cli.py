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

    @app.cli.command('send-emails')
    @click.option('--limit', default=50, show_default=True, type=int,
                  help='Maximum queued messages to try in this run.')
    def send_emails_command(limit):
        """Send queued order email with a bounded retry."""
        from app.services.mail import deliver_pending

        result = deliver_pending(limit=limit)
        click.echo(f"Sent {result['sent']} email(s); {result['failed']} failed.")
