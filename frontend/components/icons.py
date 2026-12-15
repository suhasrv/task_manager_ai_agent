import base64
import re
from functools import lru_cache
from pathlib import Path
from typing import Optional
import streamlit as st

_FRONTEND_ASSETS = Path(__file__).resolve().parent.parent / "assets"
_ICONS_DIR = _FRONTEND_ASSETS / "icons"
_FONTS_DIR = _FRONTEND_ASSETS / "fonts"


@st.cache_data(show_spinner=False)
def get_embedded_fonts_css() -> str:
    """
    Encode local custom font assets (.ttf / .otf) as base64 @font-face rules.
    Exposes Denora (display serif), Moduley (signature script), and
    Nelistia Dellasty (editorial script).
    """
    font_specs = [
        ("Denora", _FONTS_DIR / "Denora.ttf", "truetype", "400"),
        ("Denora", _FONTS_DIR / "Denora.otf", "opentype", "700"),
        ("Moduley", _FONTS_DIR / "Moduley.otf", "opentype", "400"),
        ("Nelistia Dellasty", _FONTS_DIR / "NelistiaDellasty.otf", "opentype", "400"),
    ]
    rules = []
    for family, path, fmt, weight in font_specs:
        if path.exists():
            encoded = base64.b64encode(path.read_bytes()).decode("ascii")
            mime = "font/ttf" if fmt == "truetype" else "font/otf"
            rules.append(
                f"@font-face {{\n"
                f"  font-family: '{family}';\n"
                f"  src: url('data:{mime};base64,{encoded}') format('{fmt}');\n"
                f"  font-weight: {weight};\n"
                f"  font-style: normal;\n"
                f"  font-display: swap;\n"
                f"}}"
            )
    return "\n".join(rules)


@lru_cache(maxsize=256)
def _read_raw_svg(name: str, filled: bool = False) -> str:
    """Read a Material Symbols Rounded SVG file from frontend/assets/icons."""
    suffix = "-fill" if filled else ""
    candidate = _ICONS_DIR / f"{name}{suffix}.svg"
    if not candidate.exists() and filled:
        candidate = _ICONS_DIR / f"{name}.svg"
    if not candidate.exists():
        # Geometric diamond fallback if icon name is missing
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -960 960 960">'
            '<path d="M480-120 120-480l360-360 360 360-360 360Z"/>'
            "</svg>"
        )
    return candidate.read_text(encoding="utf-8").strip()


def svg_icon(
    name: str,
    size: int = 18,
    color: str = "currentColor",
    filled: bool = False,
    cls: str = "",
) -> str:
    """
    Render an accessible inline Material Symbols Rounded SVG icon sourced from .assets.
    """
    raw = _read_raw_svg(name, filled=filled)
    # Remove hardcoded width/height on <svg> so token size controls exact geometry
    cleaned = re.sub(r'\s+(width|height)="[^"]*"', "", raw)
    cleaned = cleaned.replace(
        "<svg ",
        f'<svg width="{size}" height="{size}" fill="{color}" aria-hidden="true" ',
        1,
    )
    span_cls = f"ui-icon {cls}".strip()
    return f'<span class="{span_cls}" aria-hidden="true">{cleaned}</span>'


def icon_squircle(
    name: str,
    variant: str = "teal",
    size: int = 20,
    filled: bool = False,
    box_cls: str = "",
) -> str:
    """
    Render a Material Symbols SVG icon inside a geometric squircle container.
    """
    inner = svg_icon(name, size=size, filled=filled)
    cls = f"icon-squircle variant-{variant} {box_cls}".strip()
    return f'<span class="{cls}" aria-hidden="true">{inner}</span>'


def shape_badge(
    shape: str = "diamond",
    color: str = "#8DD017",
    size: int = 10,
    filled: bool = True,
) -> str:
    """
    Render crisp geometric vector shape markers (diamond, hexagon, circle, square,
    triangle, pentagon, star) sourced from Material Symbols Rounded geometry.
    """
    shape_map = {
        "diamond": "diamond",
        "hexagon": "hexagon",
        "circle": "circle",
        "square": "square",
        "triangle": "change_history",
        "pentagon": "pentagon",
        "star": "star",
    }
    icon_name = shape_map.get(shape, "circle")
    return svg_icon(icon_name, size=size, color=color, filled=filled, cls="shape-glyph")


def brand_hex_logo(size: int = 40) -> str:
    """
    Layered geometric hexagon mark + bolt SVG vector for sidebar and About branding.
    """
    hex_svg = svg_icon("hexagon", size=size, color="#76B900", filled=True, cls="brand-hex-bg")
    bolt_svg = svg_icon("bolt", size=int(size * 0.52), color="#000000", filled=True, cls="brand-hex-fg")
    return (
        f'<div class="brand-logo-mark" style="width:{size}px;height:{size}px;" aria-hidden="true">'
        f"{hex_svg}{bolt_svg}"
        f"</div>"
    )


def compact_html(markup: str) -> str:
    """
    Strip leading indentation and blank lines from HTML blocks so CommonMark
    never terminates an HTML block early or parses indented closing tags as code.
    """
    return "\n".join(line.strip() for line in markup.splitlines() if line.strip())


def render_html(markup: str) -> None:
    """Render compacted HTML safely inside Streamlit without Markdown blank-line breaks."""
    st.markdown(compact_html(markup), unsafe_allow_html=True)


def render_page_header(
    title: str,
    subtitle: str,
    icon_name: str,
    variant: str = "green",
    eyebrow: Optional[str] = None,
) -> None:
    """
    Render standardized hero header with Denora display typography,
    icon squircle from .assets, and geometric rule bar.
    """
    eyebrow_html = (
        f'<div class="hero-eyebrow">{shape_badge("diamond", "#8DD017", 8)}<span>{eyebrow}</span></div>'
        if eyebrow
        else ""
    )
    render_html(
        f"""
        <div class="page-hero-header">
            {icon_squircle(icon_name, variant=variant, size=24, filled=False, box_cls="hero-badge")}
            <div class="hero-copy">
                {eyebrow_html}
                <h1 class="hero-title">{title}</h1>
                <p class="hero-subtitle">{subtitle}</p>
            </div>
        </div>
        """
    )


def section_heading(
    title: str,
    icon_name: str,
    color: str = "#8DD017",
    shape_color: Optional[str] = None,
    right_html: str = "",
) -> str:
    """Return single-line HTML header for glass panels and timelines."""
    sc = shape_color or color
    return (
        f'<div class="section-header-row">'
        f'<div class="section-header-left">'
        f'{shape_badge("square", sc, size=8)}'
        f'{svg_icon(icon_name, size=18, color=color)}'
        f'<span class="section-title-text">{title}</span>'
        f"</div>"
        f"<div>{right_html}</div>"
        f"</div>"
    )
