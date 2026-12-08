"""Static checks for the Tuesday Drop design system."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CSS_DIR = ROOT / "app" / "static" / "css"
TEMPLATES = ROOT / "app" / "templates"


def css(name):
    return (CSS_DIR / name).read_text(encoding="utf-8")


def test_every_linked_stylesheet_exists():
    linked = set()
    for template in TEMPLATES.rglob("*.html"):
        linked.update(re.findall(r"css/([\w.-]+\.css)", template.read_text(encoding="utf-8")))

    assert "base.css" in linked
    assert len(linked) >= 9
    for name in linked:
        path = CSS_DIR / name
        assert path.is_file(), f"missing stylesheet: {name}"
        assert path.stat().st_size > 0


def test_nothing_links_the_deleted_global_stylesheet():
    for template in TEMPLATES.rglob("*.html"):
        assert "css/style.css" not in template.read_text(encoding="utf-8")


def test_palette_has_exactly_the_four_brand_tokens():
    base = css("base.css")

    assert "--ink: #0A0A0A" in base
    assert "--paper: #FFFFFF" in base
    assert "--shelf: #F2EFE8" in base
    assert "--drop: #FF3B00" in base


def test_no_gradient_fills_or_glass_in_stylesheets():
    # The only radial-gradients are the 1px paper dot textures on the home page.
    allowed = {
        "radial-gradient(var(--ink) 1px, transparent 1px)",
        "radial-gradient(currentColor 1px, transparent 1px)",
    }

    for path in CSS_DIR.glob("*.css"):
        text = path.read_text(encoding="utf-8")
        assert "linear-gradient" not in text, path.name
        assert "backdrop-filter" not in text, path.name
        for gradient in re.findall(r"radial-gradient\([^;]+\)", text):
            assert gradient in allowed, f"{path.name}: {gradient}"


def test_anton_is_self_hosted_and_loaded():
    base = css("base.css")
    font = ROOT / "app" / "static" / "fonts" / "anton-latin.woff2"

    assert font.is_file()
    assert font.stat().st_size > 5_000
    assert font.read_bytes()[:4] == b"wOF2"
    assert "font-display: swap" in base
    assert "anton-latin.woff2" in base


def test_product_grid_is_two_three_and_four_columns():
    base = css("base.css")

    assert "grid-template-columns: repeat(2, minmax(0, 1fr))" in base
    assert "grid-template-columns: repeat(3, minmax(0, 1fr))" in base
    assert "grid-template-columns: repeat(4, minmax(0, 1fr))" in base
    assert "@media (min-width: 768px)" in base
    assert "@media (min-width: 1024px)" in base


def test_ticker_pauses_and_reduced_motion_stops_it():
    base = css("base.css")

    assert ".ticker:hover .ticker-track { animation-play-state: paused; }" in base
    assert "prefers-reduced-motion: reduce" in base
    assert ".ticker-track { animation: none; }" in base


def test_mobile_menu_hooks_and_sticky_buy_bar():
    base_html = (TEMPLATES / "base.html").read_text(encoding="utf-8")
    detail_css = css("product_detail.css")

    assert 'id="navToggle"' in base_html
    assert 'aria-expanded="false"' in base_html
    assert 'aria-controls="navMenu"' in base_html
    assert "menu.classList.toggle('open', open)" in base_html
    assert "event.key === 'Escape'" in base_html

    assert ".sticky-buy {" in detail_css
    assert "position: fixed" in detail_css
    assert ".sticky-buy { display: none; }" in detail_css


def test_cards_use_panel_borders_and_numbering():
    base = css("base.css")

    assert "counter-increment: product" in base
    assert 'content: "NO." counter(product, decimal-leading-zero)' in base
    assert "transform: translate(-2px, -2px)" in base
    assert "box-shadow: 4px 4px 0 var(--ink)" in base
