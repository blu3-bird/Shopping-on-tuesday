"""
Public-facing routes for the main user interface.

This module defines the routes responsible for rendering the homepage,
product listings, and individual product details. These routes fetch data
from the Product model and display it to users through the corresponding
HTML templates.

Routes:
    - /               : Homepage with featured products.
    - /products       : Full list of available products.
    - /products/<id>  : Detailed view of a specific product with related items.
"""

from app.main import main
from flask import Response, current_app, make_response, render_template, url_for
from app.constants import FEATURED_PRODUCTS_LIMIT, RELATED_PRODUCTS_LIMIT
from app.models import Product
from app.services.products import published_query
from app.utils import get_recently_viewed, add_to_recently_viewed

@main.route('/')
def index():
    """
    Render the homepage with featured products.

    Fetches a limited number of products from the database to display
    on the homepage as featured or latest items.
    """

    featured_products = published_query().limit(FEATURED_PRODUCTS_LIMIT).all()

    instagram_url = current_app.config["INSTAGRAM_URL"]

    return render_template(
        'main/index.html',
        products=featured_products,
        instagram_url=instagram_url
    )


@main.route('/products')
def products():
    """
    Display the complete list of products.

    Retrieves all available products from the database and renders them
    on the main products listing page.

    Returns:
        Response: Rendered products listing HTML page with all products.
    """
    all_products = published_query().all()
    return render_template ('main/products.html', products=all_products)


@main.route('/products/<int:product_id>')
def product_detail(product_id):
    
    # A draft is not in the shop. The admin preview shows it instead.
    product = published_query().filter(Product.id == product_id).first_or_404()

    related_products = published_query().filter(
        Product.category == product.category,
        Product.id != product.id
    ).limit(RELATED_PRODUCTS_LIMIT).all()


    recently_viewed_products = []
    recently_viewed_ids = get_recently_viewed()

    if recently_viewed_ids:
        recently_viewed_products = published_query().filter(
            Product.id.in_(recently_viewed_ids),
            Product.id != product.id
        ).all()

        recently_viewed_products.sort(
            key=lambda p : recently_viewed_ids.index(p.id)
        ) 

    response = make_response(
        render_template(
            'main/product_detail.html',
            product = product,
            related_products=related_products,
            recently_viewed_products = recently_viewed_products
        )
    )

    response = add_to_recently_viewed(response, product_id)

    return response

@main.route('/healthz')
def healthz():
    """Small check for the uptime pinger: the app, the database and Redis.

    Returns 200 when all checks pass and 503 when one fails.
    """

    from flask import current_app, jsonify
    from sqlalchemy import text

    from app import db

    checks = {}
    ok = True

    try:
        db.session.execute(text('SELECT 1'))
        checks['database'] = 'ok'
    except Exception:
        checks['database'] = 'down'
        ok = False

    client = current_app.extensions.get('redis_session')
    if client is not None:
        try:
            client.ping()
            checks['redis'] = 'ok'
        except Exception:
            checks['redis'] = 'down'
            ok = False

    return jsonify(status='ok' if ok else 'down', checks=checks), (200 if ok else 503)


@main.route('/robots.txt')
def robots():
    """Crawler rules: hide private areas, point to the sitemap."""
    sitemap_url = url_for('main.sitemap', _external=True)
    lines = [
        'User-agent: *',
        'Disallow: /admin',
        'Disallow: /auth',
        'Disallow: /cart',
        'Disallow: /checkout',
        'Disallow: /order',
        'Disallow: /orders',
        'Disallow: /healthz',
        '',
        f'Sitemap: {sitemap_url}',
        '',
    ]
    return Response('\n'.join(lines), mimetype='text/plain')


@main.route('/sitemap.xml')
def sitemap():
    """List the public pages and every product for search engines."""
    urls = [
        url_for('main.index', _external=True),
        url_for('main.products', _external=True),
    ]
    for product in published_query().order_by(Product.id).all():
        urls.append(url_for('main.product_detail', product_id=product.id, _external=True))

    entries = [f'  <url><loc>{url}</loc></url>' for url in urls]
    xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + '\n'.join(entries)
        + '\n</urlset>\n'
    )
    return Response(xml, mimetype='application/xml')
