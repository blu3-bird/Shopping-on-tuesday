"""
Admin route handlers for managing products and dashboard functionalities.

This module contains all the routes related to the admin panel, including:
- Displaying dashboard metrics
- Listing products
- Creating new products
- Editing existing products
- Deleting products

These routes are protected by authentication and interact with the Product model
to perform CRUD operations. Proper error handling and database transaction safety
are implemented for all write operations.
"""

from datetime import datetime

from flask import redirect, render_template, flash, url_for, request, jsonify
from flask_login import login_required
from app.admin import admin
from app.constants import LOW_STOCK_THRESHOLD, RECENT_PRODUCTS_LIMIT, CATEGORY_ANIME, CATEGORY_STATIONERY
from app.models import Product , ProductImage
from sqlalchemy.exc import DataError , OperationalError , IntegrityError,SQLAlchemyError
from app.admin.forms import ProductForm
from app.permissions import admin_required
from app.services.products import save_product
from app import db


@admin.route('/')
@admin_required
@login_required
def dashboard():
    """
    Display the admin dashboard with product statistics.

    This route gathers various product-related metrics such as total count,
    category-wise counts, low-stock product count, and recently added products.
    The data is then rendered on the dashboard page.

    Returns:
        Response: Rendered admin dashboard HTML page with product statistics.
    """

    total_products=Product.query.count()
    anime_count=Product.query.filter_by(category=CATEGORY_ANIME).count()
    stationery_count = Product.query.filter_by(category=CATEGORY_STATIONERY).count()
    low_stock=Product.query.filter(Product.stock < LOW_STOCK_THRESHOLD).count()
    out_of_stock = Product.query.filter(Product.stock == 0).count()

    recent_products = Product.query.order_by(Product.created_at.desc()).limit(RECENT_PRODUCTS_LIMIT).all()

    return render_template('admin/dashboard.html',
                           total_products=total_products,
                           anime_count=anime_count,
                           stationery_count=stationery_count,
                           low_stock=low_stock,
                           out_of_stock=out_of_stock,
                           recent_products=recent_products)

@admin.route('/products')
@admin_required
@login_required
def products_list():
    """
    Display the list of all products for the admin.

    Products are shown in descending order of their creation date.

    Returns:
        Response: Rendered HTML page displaying the product list.
    """

    products = Product.query.order_by(Product.created_at.desc()).all()
    return render_template('admin/product_list.html',products = products)

@admin.route('/add-product',methods=['GET','POST'])
@admin_required
@login_required
def add_product():

    form = ProductForm()

    if form.validate_on_submit():
        product = save_product(
            form,
            image_urls=request.form.getlist('image_urls[]'),
            primary_index=request.form.get('primary_image', 0),
        )

        if product.is_published:
            flash(f'{product.name} is successfully added', 'success')
        else:
            flash(f'{product.name} is saved as a draft. Publish it to show it in the shop.', 'success')

        return redirect(url_for('admin.products_list'))

    # A new product starts as a draft.
    form.status.data = 'draft'
    return render_template('admin/add_product.html', form=form)

@admin.route('/edit-product/<int:product_id>', methods=['GET', 'POST'])
@admin_required
@login_required
def edit_product(product_id):
    """
    to edit the existing products
    """

    product = Product.query.get_or_404(product_id)

    form = ProductForm()

    if form.validate_on_submit():
        save_product(
            form,
            product=product,
            new_image_urls=request.form.getlist('new_image_urls[]'),
            delete_image_ids=request.form.getlist('delete_images[]'),
            primary_image_id=request.form.get('primary_image'),
        )
        flash(f'Product {product.name} updated successfully,', 'success')
        return redirect(url_for('admin.products_list'))

    #Pre-populate form
    form.status.data = product.status
    form.name.data = product.name
    form.price.data = product.price
    form.description.data = product.description
    form.stock.data = product.stock
    form.category.data = product.category
    form.image_url.data = product.image_url
    form.original_price.data = product.original_price
    form.discount_percentage.data = product.discount_percentage
    form.highlights.data = product.highlights

    # existin images
    existing_images = product.images.order_by(ProductImage.display_order).all()

    return render_template('admin/edit_product.html',
                           existing_images=existing_images,
                           form=form,
                           product=product)


@admin.route('/products/<int:product_id>/preview')
@admin_required
@login_required
def preview_product(product_id):
    """Show a product on the real product page, draft or not.

    The shop hides a draft. This page lets an admin look at it before it
    goes live. Only an admin can open it.
    """

    product = Product.query.get_or_404(product_id)
    return render_template(
        'main/product_detail.html',
        product=product,
        related_products=[],
        recently_viewed_products=[],
    )



@admin.route('/delete-product/<int:product_id>',methods=['POST'])
@admin_required
@login_required
def delete_product(product_id):
    """
    Delete a product from the database.

    Fetches the product by ID and removes it. Rolls back on errors.

    Args:
        product_id (int): ID of the product to delete.

    Returns:
        Response: Redirect to product list page after deletion or rollback.
    """

    product = Product.query.get_or_404(product_id)

    product_name = product.name

    # Keep a product that old orders point at, so order history stays intact.
    if product.order_items:
        product.status = 'archived'
        product.archived_at = datetime.utcnow()
        db.session.commit()
        flash(f'Product {product_name} is archived because old orders use it.', 'success')
        return redirect(url_for('admin.products_list'))

    try:
        db.session.delete(product)
        db.session.commit()

        flash(f'Product {product_name} is deleted successfully!','success')
        return redirect(url_for('admin.products_list'))
    except (DataError, OperationalError, SQLAlchemyError, IntegrityError) as e:
        db.session.rollback()
        flash('Something went wrong, Please try again','error')
        return redirect(url_for('admin.products_list'))


@admin.route('/import-meesho', methods=['GET', 'POST'])
@admin_required
@login_required
def import_meesho():
    """
    Import a product from Meesho via scraping.

    GET: Show the import form.
    POST: Scrape the Meesho URL and create a product (draft, not published).
    """
    from app.services.meesho_scraper import scrape_product, is_meesho_url

    if request.method == 'POST':
        meesho_url = request.form.get('meesho_url', '').strip()
        markup = request.form.get('markup_percentage', 20).strip()

        if not meesho_url:
            flash('Please enter a Meesho product URL', 'error')
            return render_template('admin/import_meesho.html')

        if not is_meesho_url(meesho_url):
            flash('URL must be from meesho.com', 'error')
            return render_template('admin/import_meesho.html')

        try:
            markup_pct = float(markup) if markup else 20.0
        except ValueError:
            markup_pct = 20.0

        try:
            data = scrape_product(meesho_url)
        except Exception as e:
            flash(f'Failed to scrape Meesho product: {str(e)}', 'error')
            return render_template('admin/import_meesho.html')

        # Calculate selling price with markup
        meesho_price = data.get('price') or 0
        selling_price = round(meesho_price * (1 + markup_pct / 100), 2) if meesho_price else 0

        product = Product(
            name=data.get('title', 'Untitled Product'),
            price=selling_price,
            description=data.get('description', ''),
            category=data.get('category', 'general'),
            stock=data.get('stock', 1),
            image_url=data['image_urls'][0] if data.get('image_urls') else None,
            source_url=data['source_url'],
            meesho_price=meesho_price,
            markup_percentage=markup_pct,
            is_imported=True,
        )

        db.session.add(product)
        db.session.flush()

        # Add additional images
        for idx, img_url in enumerate(data.get('image_urls', [])[1:], start=1):
            image = ProductImage(
                product_id=product.id,
                image_url=img_url,
                display_order=idx,
                is_primary=False,
            )
            db.session.add(image)

        db.session.commit()

        flash(
            f'Imported "{product.name}" from Meesho. '
            f'Meesho price: ₹{meesho_price}, Your price: ₹{selling_price}',
            'success',
        )
        return redirect(url_for('admin.products_list'))

    return render_template('admin/import_meesho.html')


@admin.route('/meesho')
@admin_required
@login_required
def meesho_list():
    """Show clipped Meesho products, ready to post to the shop."""
    from app.models import MeeshoProduct
    from app.services import meesho as meesho_service

    rows = MeeshoProduct.query.order_by(
        MeeshoProduct.updated_at.desc(), MeeshoProduct.id.desc()
    ).all()
    clip_url = url_for('admin.meesho_clip', _external=True)
    return render_template(
        'admin/meesho_list.html',
        rows=rows,
        markup=meesho_service.DEFAULT_MARKUP,
        bookmarklet=meesho_service.bookmarklet_href(clip_url),
        selling_price=meesho_service.selling_price,
        product_changes=meesho_service.product_changes,
    )


@admin.route('/meesho/clip', methods=['GET', 'POST'])
@admin_required
@login_required
def meesho_clip():
    """Clip page. GET shows the preview; POST saves the clipped JSON."""
    from app.services import meesho as meesho_service

    if request.method == 'POST':
        data = request.get_json(silent=True)
        try:
            row, created = meesho_service.save_clip(data)
        except ValueError as err:
            return jsonify(ok=False, error=str(err)), 400
        return jsonify(ok=True, id=row.id, created=created)

    return render_template('admin/meesho_clip.html')


@admin.route('/meesho/clip/batch', methods=['POST'])
@admin_required
@login_required
def meesho_batch_clip():
    """Save many clipped Meesho products in one request."""
    from app.services import meesho as meesho_service

    payload = request.get_json(silent=True)
    items = payload.get('products') if isinstance(payload, dict) else None
    try:
        result = meesho_service.save_clips(items)
    except ValueError as err:
        return jsonify(ok=False, error=str(err)), 400
    return jsonify(ok=True, **result)


@admin.route('/meesho/post', methods=['POST'])
@admin_required
@login_required
def meesho_post():
    """Turn the ticked Meesho rows into draft shop products."""
    from app.services import meesho as meesho_service

    ids = [int(value) for value in request.form.getlist('selected') if value.isdigit()]
    try:
        markup = float(request.form.get('markup_percentage', meesho_service.DEFAULT_MARKUP))
    except ValueError:
        markup = meesho_service.DEFAULT_MARKUP
    markup = max(0.0, min(500.0, markup))

    if not ids:
        flash('Tick at least one Meesho product first.', 'error')
        return redirect(url_for('admin.meesho_list'))

    posted = meesho_service.post_selected(ids, markup)
    if posted:
        flash(
            f'{len(posted)} product(s) posted as drafts. '
            'Open the product list to edit and publish.',
            'success',
        )
    else:
        flash('Those products are already posted.', 'error')
    return redirect(url_for('admin.meesho_list'))


@admin.route('/meesho/<int:row_id>/sync', methods=['POST'])
@admin_required
@login_required
def meesho_sync(row_id):
    """Push the latest Meesho price and stock to the linked shop product."""
    from app.models import MeeshoProduct
    from app.services import meesho as meesho_service

    row = db.session.get(MeeshoProduct, row_id)
    if row and row.is_posted and meesho_service.product_changes(row):
        meesho_service.sync_product(row)
        flash('Shop product updated from Meesho.', 'success')
    else:
        flash('This Meesho product has no new changes to push.', 'error')
    return redirect(url_for('admin.meesho_list'))
