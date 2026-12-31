#!/usr/bin/env python3
"""Build the portfolio's static Pages site without modifying source artwork."""

from __future__ import annotations

import argparse
import html
import math
import shutil
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

from PIL import Image, ImageOps

# Widths for small screens, high-DPI displays and larger gallery cards.
PREVIEW_WIDTHS = (480, 800, 1200, 1600, 1920)
GALLERY_SIZES = (
    "(max-width: 650px) 88vw, "
    "(max-width: 850px) calc(44vw - 9px), "
    "(max-width: 1272px) calc(29.333vw - 12px), 362px"
)
PUBLIC_EXTENSIONS = {
    ".html", ".css", ".js", ".ico", ".svg", ".png", ".jpg", ".jpeg",
    ".webp", ".gif", ".webmanifest", ".xml", ".txt", ".woff", ".woff2",
}
SUPPORTED_FORMATS = {"PNG", "JPEG", "WEBP"}


@dataclass(frozen=True)
class Preview:
    url: str
    width: int
    size: int


@dataclass(frozen=True)
class Artwork:
    width: int
    height: int
    original_size: int
    variants: tuple[Preview, ...]


class PreviewBuilder:
    def __init__(self, root: Path, output: Path):
        self.root = root
        self.output = output
        self.images = (root / "images").resolve()
        self.cache: dict[Path, Artwork | None] = {}

    def local_artwork(self, src: str) -> Path | None:
        url = urlsplit(src)
        if url.scheme or url.netloc or url.query or url.fragment:
            return None
        path = (self.root / unquote(url.path)).resolve()
        if not path.is_relative_to(self.images):
            return None
        if path.is_relative_to(self.images / "previews"):
            return None
        return path

    def artwork(self, source: Path) -> Artwork | None:
        if source not in self.cache:
            self.cache[source] = self._generate(source)
        return self.cache[source]

    def _generate(self, source: Path) -> Artwork | None:
        if not source.is_file():
            print(f"WARNING: Missing artwork: {source.relative_to(self.root)}")
            return None

        try:
            with Image.open(source) as original:
                # Keep animation, high-bit-depth and unusual color modes untouched.
                if (
                    original.format not in SUPPORTED_FORMATS
                    or getattr(original, "is_animated", False)
                    or original.mode not in {"RGB", "RGBA", "L", "LA", "P"}
                ):
                    print(f"Skipping unsupported or animated artwork: {source.name}")
                    return None

                icc = original.info.get("icc_profile")
                if icc and original.mode in {"L", "LA"}:
                    print(f"Keeping original grayscale color profile: {source.name}")
                    return None
                # An untagged image is shown in sRGB by browsers. For unusual PNG
                # gamma/chromaticity metadata, don't risk changing its colors.
                if not icc and "srgb" not in original.info and (
                    "chromaticity" in original.info
                    or (
                        "gamma" in original.info
                        and abs(original.info["gamma"] - 0.45455) > 0.015
                    )
                ):
                    print(f"Keeping original nonstandard color metadata: {source.name}")
                    return None

                oriented = ImageOps.exif_transpose(original)
                mode = "RGBA" if (
                    "A" in oriented.getbands() or "transparency" in oriented.info
                ) else "RGB"
                artwork = oriented.convert(mode)
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            print(f"WARNING: Could not read {source.name}: {exc}")
            return None

        width, height = artwork.size
        original_size = source.stat().st_size
        relative = source.relative_to(self.images)
        original_url = quote(source.relative_to(self.root).as_posix(), safe="/")
        variants: list[Preview] = []
        # Never enlarge a small original.
        candidate_widths = sorted({min(w, width) for w in PREVIEW_WIDTHS})
        use_original = False

        for target_width in candidate_widths:
            target_height = max(1, round(height * target_width / width))
            if target_width == width:
                resized = artwork
            else:
                resized = artwork.resize(
                    (target_width, target_height), Image.Resampling.LANCZOS
                )
            # Include the source extension in the name to avoid collisions.
            preview = Path("images/previews") / relative.parent / (
                f"{relative.name}.w{target_width}.webp"
            )
            dest = self.output / preview
            dest.parent.mkdir(parents=True, exist_ok=True)
            options = {"lossless": True, "method": 4, "exact": True}
            if icc:
                options["icc_profile"] = icc
            resized.save(dest, "WEBP", **options)
            size = dest.stat().st_size
            # Don't ship a preview if the original is already smaller.
            if size >= original_size:
                dest.unlink()
                use_original = True
                continue
            variants.append(Preview(quote(preview.as_posix(), safe="/"), target_width, size))

        if use_original and not any(v.width == width for v in variants):
            variants.append(Preview(original_url, width, original_size))
        variants.sort(key=lambda variant: variant.width)
        sizes = ", ".join(f"{v.width}w {v.size / 1024:.0f} KiB" for v in variants)
        print(f"{relative}: {width}x{height}, original {original_size / 1024:.0f} KiB"
              f" -> {sizes or 'original kept'}")
        return Artwork(width, height, original_size, tuple(variants))


class ArtworkHTML(HTMLParser):
    """Rewrite only artwork img start tags in the generated HTML, not source HTML."""

    def __init__(self, source: str, page: str, builder: PreviewBuilder):
        super().__init__(convert_charrefs=False)
        self.source = source
        self.page = page
        self.builder = builder
        self.line_offsets = [0]
        for line in source.splitlines(keepends=True):
            self.line_offsets.append(self.line_offsets[-1] + len(line))
        self.edits: list[tuple[int, int, str]] = []
        self.image_count = 0

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)

    def handle_starttag(self, tag, attrs):
        if tag != "img":
            return
        values = dict(attrs)
        if not values.get("src"):
            return
        source = self.builder.local_artwork(values["src"])
        if source is None:
            return
        self.image_count += 1
        hero = self.page == "index.html" and self.image_count == 1
        eager = hero or (self.page == "portfolio.html" and self.image_count <= 3)

        # First visible images load immediately; later artwork loads on approach.
        if "loading" not in values:
            values["loading"] = "eager" if eager else "lazy"
        values.setdefault("decoding", "async")
        if hero:
            values["fetchpriority"] = "high"

        art = self.builder.artwork(source)
        if art:
            values["width"] = str(art.width)
            values["height"] = str(art.height)
            # Explicitly mark the aspect ratio to prevent relayout in the gallery.
            if art.variants:
                values["src"] = art.variants[0].url
                if len(art.variants) > 1:
                    values["srcset"] = ", ".join(
                        f"{v.url} {v.width}w" for v in art.variants
                    )
                    # The hero uses object-fit: cover in a fixed-height frame.
                    # Allow enough source width to cover the frame sharply.
                    if hero:
                        ratio = art.width / art.height
                        mobile = max(332, math.ceil(360 * ratio))
                        desktop = max(332, math.ceil(440 * ratio))
                        values["sizes"] = f"(max-width: 650px) {mobile}px, {desktop}px"
                    else:
                        values["sizes"] = GALLERY_SIZES
                else:
                    values.pop("srcset", None)
                    values.pop("sizes", None)

        rendered = "<img " + " ".join(
            name if value is None else f'{name}="{html.escape(value, quote=True)}"'
            for name, value in values.items()
        ) + ">"
        line, column = self.getpos()
        start = self.line_offsets[line - 1] + column
        end = start + len(self.get_starttag_text())
        self.edits.append((start, end, rendered))

    def result(self):
        self.feed(self.source)
        self.close()
        result = self.source
        for start, end, replacement in reversed(self.edits):
            result = result[:start] + replacement + result[end:]
        return result


def build(root: Path, output: Path):
    root = root.resolve()
    output = output.resolve()
    if output == root or output.is_relative_to(root / "images"):
        raise ValueError("Output must be separate from the source artwork.")
    if output.exists() and (not output.is_dir() or any(output.iterdir())):
        raise ValueError("Output directory must be empty.")
    output.mkdir(parents=True, exist_ok=True)

    # Publish only the website, not build tools or repository configuration.
    for source in root.iterdir():
        if (source.is_file() and source.suffix.lower() in PUBLIC_EXTENSIONS
                and source.name != "requirements.txt"):
            shutil.copy2(source, output / source.name)
    shutil.copytree(
        root / "images",
        output / "images",
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".gitkeep", "previews"),
    )

    builder = PreviewBuilder(root, output)
    for page in sorted(root.glob("*.html")):
        text = page.read_text(encoding="utf-8")
        generated = ArtworkHTML(text, page.name, builder).result()
        (output / page.name).write_text(generated, encoding="utf-8")
    (output / ".nojekyll").touch()
    print(f"Built {output} — originals untouched; previews generated for {len(builder.cache)} linked files.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    parser.add_argument("--output", type=Path, default=Path("_site"))
    args = parser.parse_args()
    build(args.root, args.output)
